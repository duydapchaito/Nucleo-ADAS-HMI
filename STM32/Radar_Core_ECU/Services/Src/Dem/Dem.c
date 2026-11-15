/**
 * @file    Dem.c
 * @brief   Triển khai Diagnostic Event Manager (DEM): Debounce, Aging 40 chu kỳ,
 *          Freeze Frame Snapshot, Khóa lỗi Critical và đồng bộ NvM EEPROM AT24C02.
 */

#include "Dem/Dem.h"
#include "Cdd_Eeprom.h"
#include "Rte_Radar.h"
#include "Log.h"
#include <string.h>

#define DEM_NVM_MAGIC_BYTE      0xA5U
#define DEM_NVM_RECORD_SIZE     8U      /**< 8 Bytes/Event = Khít 1 Page vật lý của AT24C02 */

#define DEM_FLAG_CLEAR_LOCKED   0x01U
#define DEM_FLAG_HAS_SNAPSHOT   0x02U

/** @brief Cấu hình hằng số tĩnh cho từng sự kiện lỗi (ROM) */
typedef struct {
    uint32_t    dtcCode;            /**< Mã DTC 24-bit chuẩn ISO 14229 */
    int16_t     debounceFailLimit;  /**< Ngưỡng khẳng định lỗi (Counter) */
    int16_t     debouncePassLimit;  /**< Ngưỡng khẳng định hết lỗi */
    int16_t     stepUp;             /**< Bước tăng khi PREFAILED */
    int16_t     stepDown;           /**< Bước giảm khi PREPASSED */
    bool        isCritical;         /**< true: Lỗi hệ thống/cần số (Ghim cứng); false: Lỗi ngoại vi */
    bool        agingAllowed;       /**< true: Cho phép tự xóa sau 40 chu kỳ sạch lỗi */
} Dem_EventConfigType;

/** @brief Cấu trúc trạng thái động của từng sự kiện lỗi trong RAM */
typedef struct {
    uint8_t                 statusMask;
    uint8_t                 faultOccurCounter;
    uint8_t                 agingCounter;
    int16_t                 debounceCounter;
    uint16_t                healingTickCounter; /**< Đếm số chu kỳ 25ms khỏe mạnh liên tiếp để tăng Aging */
    bool                    clearLocked;        /**< true = Chặn lệnh 0x14, bắt buộc qua Routine 0x31 */
    bool                    hasSnapshot;
    bool                    nvmDirty;           /**< Cờ báo cần đồng bộ xuống EEPROM ở nền */
    Dem_SnapshotDataType    snapshot;
} Dem_EventRamEntryType;

/* Bảng cấu hình tĩnh cho 6 sự kiện lỗi của Radar Core ECU */
static const Dem_EventConfigType s_DemConfigTable[DEM_EVENT_ID_MAX] = {
    /* 0: USS_FL_TIMEOUT (Mất Echo 8 lần quét liên tiếp -> Confirm lỗi, cho phép Aging) */
    { 0x900111UL, 8, -4,    1, 1, false, true },
    /* 1: USS_FR_TIMEOUT */
    { 0x900211UL, 8, -4,    1, 1, false, true },
    /* 2: USS_RL_TIMEOUT */
    { 0x900311UL, 8, -4,    1, 1, false, true },
    /* 3: USS_RR_TIMEOUT */
    { 0x900411UL, 8, -4,    1, 1, false, true },
    /* 4: GEAR_FAULT (Critical Safety: Xảy ra 1 lần là bắt ngay, KHÔNG Aging, khóa xóa 0x14!) */
    { 0xC10087UL, 1, -10,   1, 1, true, false },
    /* 5: EEPROM_FAULT (Critical Memory) */
    { 0xA00144UL, 2, -4,    1, 1, true, false }
};

static Dem_EventRamEntryType s_DemRamTable[DEM_EVENT_ID_MAX];

/* ==================================================================== */
/* CÁC HÀM NỘI BỘ XỬ LÝ SNAPSHOT & LƯU TRỮ EEPROM                       */
/* ==================================================================== */

static inline uint8_t Dem_GetNvmAddress(Dem_EventIdType eventId)
{
    return (uint8_t)(NVM_ADDR_DTC_START_BLOCK + ((uint8_t)eventId * DEM_NVM_RECORD_SIZE));
}

static void Dem_CaptureEnvironmentSnapshot(Dem_SnapshotDataType *pSnap)
{
    uint16_t dist6[RTE_MAX_SENSORS];
    uint8_t errMask = 0U;
    uint16_t minDist = Rte_Prm_GetMaxSensorRange();

    Rte_Read_AllDistancesAndErr(dist6, &errMask);
    for (uint8_t i = 0U; i < (uint8_t)RTE_MAX_SENSORS; i++)
    {
        if (dist6[i] < minDist) {
            minDist = dist6[i];
        }
    }

    uint16_t half = minDist >> 1U;
    pSnap->gear         = (uint8_t)Rte_Read_Gear();
    pSnap->warnLevel    = Rte_Read_WarnLevel();
    pSnap->minDistHalf  = (half > 255U) ? 255U : (uint8_t)half;
    pSnap->errMask      = errMask | Rte_Read_GearFaultMask();
}

static bool Dem_SyncEventToNvm(Dem_EventIdType eventId)
{
    /* Không cố ghi vào EEPROM nếu chính EEPROM đang bị hỏng */
    if (eventId == DEM_EVENT_ID_EEPROM_FAULT) {
        s_DemRamTable[eventId].nvmDirty = false;
        return true;
    }

    const Dem_EventRamEntryType *pEntry = &s_DemRamTable[eventId];
    uint8_t rawPage[DEM_NVM_RECORD_SIZE];

    uint8_t flags = 0U;
    if (pEntry->clearLocked) { flags |= DEM_FLAG_CLEAR_LOCKED; }
    if (pEntry->hasSnapshot) { flags |= DEM_FLAG_HAS_SNAPSHOT; }

    rawPage[0] = DEM_NVM_MAGIC_BYTE;
    rawPage[1] = pEntry->statusMask;
    rawPage[2] = pEntry->faultOccurCounter;
    rawPage[3] = pEntry->agingCounter;
    rawPage[4] = flags;
    rawPage[5] = (uint8_t)(((pEntry->snapshot.warnLevel & 0x0FU) << 4U) | (pEntry->snapshot.gear & 0x0FU));
    rawPage[6] = pEntry->snapshot.minDistHalf;
    rawPage[7] = pEntry->snapshot.errMask;

    if (Cdd_Eeprom_WriteBuffer(Dem_GetNvmAddress(eventId), rawPage, DEM_NVM_RECORD_SIZE) == CDD_EEPROM_OK) {
        s_DemRamTable[eventId].nvmDirty = false;
        return true;
    }

    LOG_E("DEM: Failed to write NvM for Event %u", (unsigned int)eventId);
    return false;
}

static void Dem_ResetEventEntryToDefault(Dem_EventIdType eventId)
{
    Dem_EventRamEntryType *pEntry = &s_DemRamTable[eventId];
    memset(pEntry, 0x00, sizeof(Dem_EventRamEntryType));
}

/* ==================================================================== */
/* KHỞI TẠO VÀ XỬ LÝ ĐỊNH KỲ (MAIN FUNCTION)                            */
/* ==================================================================== */

void Dem_Init(void)
{
    memset(s_DemRamTable, 0x00, sizeof(s_DemRamTable));

    uint8_t rawPage[DEM_NVM_RECORD_SIZE];
    uint8_t restoredCount = 0U;

    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        Dem_EventIdType evId = (Dem_EventIdType)i;
        if (Cdd_Eeprom_ReadBuffer(Dem_GetNvmAddress(evId), rawPage, DEM_NVM_RECORD_SIZE) == CDD_EEPROM_OK) {
            if (rawPage[0] == DEM_NVM_MAGIC_BYTE) {
                Dem_EventRamEntryType *pEntry = &s_DemRamTable[i];
                /* Khi mới khởi động (New Operation Cycle), xóa cờ testFailed tức thời nhưng giữ nguyên Confirmed/Pending */
                pEntry->statusMask              = rawPage[1] & (uint8_t)(~DEM_DTC_STATUS_TEST_FAILED);
                pEntry->faultOccurCounter       = rawPage[2];
                pEntry->agingCounter            = rawPage[3];
                pEntry->clearLocked             = ((rawPage[4] & DEM_FLAG_CLEAR_LOCKED) != 0U);
                pEntry->hasSnapshot             = ((rawPage[4] & DEM_FLAG_HAS_SNAPSHOT) != 0U);
                pEntry->snapshot.warnLevel      = (rawPage[5] >> 4U) & 0x0FU;
                pEntry->snapshot.gear           = rawPage[5] & 0x0FU;
                pEntry->snapshot.minDistHalf    = rawPage[6];
                pEntry->snapshot.errMask        = rawPage[7];

                if ((pEntry->statusMask & DEM_DTC_STATUS_CONFIRMED_DTC) != 0U) {
                    restoredCount++;
                }
            } else {
                /* Ô nhớ EEPROM chưa từng được định dạng -> Ghi giá trị sạch ban đầu */
                Dem_ResetEventEntryToDefault(evId);
                (void)Dem_SyncEventToNvm(evId);
            }
        } else {
            /* Bản thân EEPROM không phản hồi lúc boot -> Báo lỗi DTC EEPROM ngay trong RAM */
            Dem_ReportErrorStatus(DEM_EVENT_ID_EEPROM_FAULT, DEM_EVENT_STATUS_FAILED);
            break;
        }
    }

    LOG_I("DEM: Initialized. Restored %u confirmed DTC(s) from EEPROM.", (unsigned int)restoredCount);
}

void Dem_ReportErrorStatus(Dem_EventIdType EventId, Dem_EventStatusType EventStatus)
{
    if (EventId >= DEM_EVENT_ID_MAX) {
        return;
    }

    const Dem_EventConfigType *pCfg = &s_DemConfigTable[EventId];
    Dem_EventRamEntryType *pEntry = &s_DemRamTable[EventId];

    /* 1. Cập nhật bộ đếm Debounce theo trạng thái báo về */
    if (EventStatus == DEM_EVENT_STATUS_FAILED) {
        pEntry->debounceCounter = pCfg->debounceFailLimit;
    } else if (EventStatus == DEM_EVENT_STATUS_PASSED) {
        pEntry->debounceCounter = pCfg->debouncePassLimit;
    } else if (EventStatus == DEM_EVENT_STATUS_PREFAILED) {
        if (pEntry->debounceCounter < 0) {
            pEntry->debounceCounter = 0; /* Jump-to-Zero khi đảo chiều lỗi */
        }
        pEntry->debounceCounter += pCfg->stepUp;
        if (pEntry->debounceCounter > pCfg->debounceFailLimit) {
            pEntry->debounceCounter = pCfg->debounceFailLimit;
        }
    } else { /* DEM_EVENT_STATUS_PREPASSED */
        if (pEntry->debounceCounter > 0) {
            pEntry->debounceCounter = 0;
        }
        pEntry->debounceCounter -= pCfg->stepDown;
        if (pEntry->debounceCounter < pCfg->debouncePassLimit) {
            pEntry->debounceCounter = pCfg->debouncePassLimit;
        }
    }

    /* 2. Đánh giá ngưỡng FAILED (Xác nhận lỗi) */
    if (pEntry->debounceCounter >= pCfg->debounceFailLimit) {
        pEntry->healingTickCounter = 0U;

        bool wasCurrentlyFailed = ((pEntry->statusMask & DEM_DTC_STATUS_TEST_FAILED) != 0U);
        if (!wasCurrentlyFailed) {
            uint8_t newBits = DEM_DTC_STATUS_TEST_FAILED |
                            DEM_DTC_STATUS_TEST_FAILED_THIS_OP_CYCLE |
                            DEM_DTC_STATUS_PENDING_DTC |
                            DEM_DTC_STATUS_CONFIRMED_DTC |
                            DEM_DTC_STATUS_TEST_FAILED_SINCE_LAST_CLR;
            if (pCfg->isCritical) {
                newBits |= DEM_DTC_STATUS_WARNING_INDICATOR_REQUESTED;
                pEntry->clearLocked = true; /* Khóa cứng lệnh 0x14 đối với lỗi Critical (Cần số) */
            }

            pEntry->statusMask |= newBits;
            if (pEntry->faultOccurCounter < 255U) {
                pEntry->faultOccurCounter++;
            }
            pEntry->agingCounter = 0U;

            /* Chụp Freeze Frame Snapshot ở lần đầu tiên lỗi xuất hiện hoặc cập nhật mới nhất */
            Dem_CaptureEnvironmentSnapshot(&pEntry->snapshot);
            pEntry->hasSnapshot = true;
            pEntry->nvmDirty = true;

            LOG_W("DEM: Confirmed DTC 0x%06lX (Occur=%u, Crit=%u, Locked=%u)",
                (unsigned long)pCfg->dtcCode,
                (unsigned int)pEntry->faultOccurCounter,
                (unsigned int)pCfg->isCritical,
                (unsigned int)pEntry->clearLocked);
        }
    }
    /* 3. Đánh giá ngưỡng PASSED (Hồi phục & Xử lý Aging cho cảm biến) */
    else if (pEntry->debounceCounter <= pCfg->debouncePassLimit) {
        if ((pEntry->statusMask & DEM_DTC_STATUS_TEST_FAILED) != 0U) {
            /* Tắt cờ lỗi hiện tại (testFailed = 0), nhưng vẫn giữ ConfirmedDTC trong lịch sử */
            pEntry->statusMask &= (uint8_t)(~DEM_DTC_STATUS_TEST_FAILED);
            pEntry->nvmDirty = true;
            LOG_I("DEM: DTC 0x%06lX Recovered (Active->History)", (unsigned long)pCfg->dtcCode);
        }

        /* Cơ chế Aging: Chỉ áp dụng cho lỗi râu ria (4 mắt cảm biến) khi lỗi đang ở trạng thái History */
        if (pCfg->agingAllowed && ((pEntry->statusMask & DEM_DTC_STATUS_CONFIRMED_DTC) != 0U)) {
            pEntry->healingTickCounter++; /* Đếm 40 chu kỳ 25ms khỏe mạnh liên tiếp */
            if (pEntry->healingTickCounter >= 40U) {
                pEntry->healingTickCounter = 0U;
                if (pEntry->agingCounter < DEM_AGING_THRESHOLD_CYCLES) {
                    pEntry->agingCounter++;
                }

                if (pEntry->agingCounter >= DEM_AGING_THRESHOLD_CYCLES) {
                    /* Đủ 40 chu kỳ Aging: Tự động xóa hoàn toàn DTC cảm biến khỏi bộ nhớ! */
                    LOG_I("DEM: DTC 0x%06lX Aged Out (Counter=%u) -> Auto-Cleared!",
                        (unsigned long)pCfg->dtcCode, (unsigned int)pEntry->agingCounter);
                    Dem_ResetEventEntryToDefault(EventId);
                    pEntry->nvmDirty = true;
                }
            }
        }
    }
}

void Dem_MainFunction(uint32_t elapsedMs)
{
    (void)elapsedMs;

    /* 1. Tự động giám sát sức khỏe 4 mắt cảm biến phần cứng từ RTE Raw Ticks */
    uint32_t rawTicks[RTE_MAX_HW_SENSORS];
    Rte_Read_AllRawTicks(rawTicks);

    for (uint8_t i = 0U; i < (uint8_t)RTE_MAX_HW_SENSORS; i++)
    {
        if (rawTicks[i] == 0U) {
            Dem_ReportErrorStatus((Dem_EventIdType)i, DEM_EVENT_STATUS_PREFAILED);
        } else {
            Dem_ReportErrorStatus((Dem_EventIdType)i, DEM_EVENT_STATUS_PREPASSED);
        }
    }

    /* 2. Đồng bộ tuần tự tối đa 1 bản ghi DTC xuống EEPROM mỗi chu kỳ 25ms để không làm nghẽn Task */
    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        if (s_DemRamTable[i].nvmDirty) {
            (void)Dem_SyncEventToNvm((Dem_EventIdType)i);
            break;
        }
    }
}

/* ==================================================================== */
/* API MỞ KHÓA ROUTINE (0x31) VÀ XÓA LỖI (0x14)                         */
/* ==================================================================== */

void Dem_UnlockCriticalEventClear(Dem_EventIdType EventId)
{
    if (EventId < DEM_EVENT_ID_MAX) {
        s_DemRamTable[EventId].clearLocked = false;
        s_DemRamTable[EventId].statusMask &= (uint8_t)(~DEM_DTC_STATUS_TEST_FAILED);
        s_DemRamTable[EventId].debounceCounter = 0;
        s_DemRamTable[EventId].nvmDirty = true;
        LOG_I("DEM: Critical Event %u Unlocked by Routine! Ready for 0x14 Clear.", (unsigned int)EventId);
    }
}

bool Dem_IsEventClearLocked(Dem_EventIdType EventId)
{
    if (EventId < DEM_EVENT_ID_MAX) {
        return s_DemRamTable[EventId].clearLocked;
    }
    return false;
}

Dem_ReturnClearDTCType Dem_ClearDTC(uint32_t dtcGroup)
{
    /* Trường hợp 1: Xóa toàn bộ DTC (0xFFFFFF) */
    if (dtcGroup == DEM_DTC_GROUP_ALL_DTCS) {
        for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
        {
            Dem_EventRamEntryType *pEntry = &s_DemRamTable[i];
            if ((pEntry->statusMask != 0U) || (pEntry->hasSnapshot)) {
                if (s_DemConfigTable[i].isCritical && pEntry->clearLocked) {
                    LOG_W("DEM: Skipped clearing Critical DTC 0x%06lX (Locked! Run Routine 0x31 first).",
                        (unsigned long)s_DemConfigTable[i].dtcCode);
                } else {
                    Dem_ResetEventEntryToDefault((Dem_EventIdType)i);
                    if (!Dem_SyncEventToNvm((Dem_EventIdType)i)) {
                        return DEM_CLEAR_MEMORY_ERROR;
                    }
                }
            }
        }
        return DEM_CLEAR_OK;
    }

    /* Trường hợp 2: Xóa đích danh 1 mã DTC cụ thể */
    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        if (s_DemConfigTable[i].dtcCode == dtcGroup) {
            if (s_DemConfigTable[i].isCritical && s_DemRamTable[i].clearLocked) {
                LOG_E("DEM: Reject Clear DTC 0x%06lX -> Locked! Routine required.", (unsigned long)dtcGroup);
                return DEM_CLEAR_LOCKED_BY_ROUTINE;
            }
            Dem_ResetEventEntryToDefault((Dem_EventIdType)i);
            if (!Dem_SyncEventToNvm((Dem_EventIdType)i)) {
                return DEM_CLEAR_MEMORY_ERROR;
            }
            return DEM_CLEAR_OK;
        }
    }

    return DEM_CLEAR_WRONG_DTC;
}

/* ==================================================================== */
/* API TRUY VẤN DỮ LIỆU DTC CHO DỊCH VỤ UDS 0x19                        */
/* ==================================================================== */

uint16_t Dem_GetNumberOfDTCByStatusMask(uint8_t statusMask)
{
    uint16_t count = 0U;
    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        if ((s_DemRamTable[i].statusMask & statusMask) != 0U) {
            count++;
        }
    }
    return count;
}

uint16_t Dem_GetDTCByStatusMask(uint8_t statusMask, uint8_t *pOutBuf, uint16_t maxLen)
{
    if (pOutBuf == NULL) {
        return 0U;
    }

    uint16_t idx = 0U;
    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        uint8_t st = s_DemRamTable[i].statusMask;
        if ((st & statusMask) != 0U) {
            if ((idx + 4U) > maxLen) {
                break;
            }
            uint32_t dtc = s_DemConfigTable[i].dtcCode;
            pOutBuf[idx++] = (uint8_t)((dtc >> 16U) & 0xFFU);
            pOutBuf[idx++] = (uint8_t)((dtc >> 8U) & 0xFFU);
            pOutBuf[idx++] = (uint8_t)(dtc & 0xFFU);
            pOutBuf[idx++] = st;
        }
    }
    return idx;
}

uint16_t Dem_GetSupportedDTCs(uint8_t *pOutBuf, uint16_t maxLen)
{
    if (pOutBuf == NULL) {
        return 0U;
    }

    uint16_t idx = 0U;
    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        if ((idx + 4U) > maxLen) {
            break;
        }
        uint32_t dtc = s_DemConfigTable[i].dtcCode;
        pOutBuf[idx++] = (uint8_t)((dtc >> 16U) & 0xFFU);
        pOutBuf[idx++] = (uint8_t)((dtc >> 8U) & 0xFFU);
        pOutBuf[idx++] = (uint8_t)(dtc & 0xFFU);
        pOutBuf[idx++] = s_DemRamTable[i].statusMask;
    }
    return idx;
}

bool Dem_GetDTCSnapshotRecord(uint32_t dtcCode, uint8_t recordNum, uint8_t *pOutBuf, uint16_t *pOutLen, uint16_t maxLen)
{
    if ((pOutBuf == NULL) || (pOutLen == NULL) || (maxLen < 15U)) {
        return false;
    }
    if ((recordNum != 0x01U) && (recordNum != 0xFFU)) {
        return false;
    }

    for (uint8_t i = 0U; i < (uint8_t)DEM_EVENT_ID_MAX; i++)
    {
        if (s_DemConfigTable[i].dtcCode == dtcCode) {
            const Dem_EventRamEntryType *pEntry = &s_DemRamTable[i];
            uint16_t idx = 0U;

            /* 1. DTCAndStatusRecord (4 Bytes) */
            pOutBuf[idx++] = (uint8_t)((dtcCode >> 16U) & 0xFFU);
            pOutBuf[idx++] = (uint8_t)((dtcCode >> 8U) & 0xFFU);
            pOutBuf[idx++] = (uint8_t)(dtcCode & 0xFFU);
            pOutBuf[idx++] = pEntry->statusMask;

            if (!pEntry->hasSnapshot) {
                *pOutLen = idx;
                return true;
            }

            /* 2. SnapshotRecordNumber (0x01) + NumberOfIdentifiers (0x01) + DID 0xF1A0 */
            pOutBuf[idx++] = 0x01U;
            pOutBuf[idx++] = 0x01U;
            pOutBuf[idx++] = (uint8_t)((DEM_SNAPSHOT_DID_ENV_DATA >> 8U) & 0xFFU);
            pOutBuf[idx++] = (uint8_t)(DEM_SNAPSHOT_DID_ENV_DATA & 0xFFU);

            /* 3. Snapshot Payload (7 Bytes): [Gear, Warn, MinDistHalf, ErrMask, OccurCnt, AgingCnt, ClearLocked] */
            pOutBuf[idx++] = pEntry->snapshot.gear;
            pOutBuf[idx++] = pEntry->snapshot.warnLevel;
            pOutBuf[idx++] = pEntry->snapshot.minDistHalf;
            pOutBuf[idx++] = pEntry->snapshot.errMask;
            pOutBuf[idx++] = pEntry->faultOccurCounter;
            pOutBuf[idx++] = pEntry->agingCounter;
            pOutBuf[idx++] = pEntry->clearLocked ? 1U : 0U;

            *pOutLen = idx;
            return true;
        }
    }

    return false;
}
