/**
 * @file    Dem.h
 * @brief   Giao diện công khai (Public API) của Diagnostic Event Manager (DEM).
 */

#ifndef DEM_H
#define DEM_H

#include "Dem_Types.h"

/* Khởi tạo DEM (Đọc khôi phục bảng DTC từ EEPROM AT24C02) và hàm chu kỳ 25ms */
void Dem_Init(void);
void Dem_MainFunction(uint32_t elapsedMs);

/* API dành cho BSW / RTE / SWC báo cáo trạng thái lỗi thời gian thực */
void Dem_ReportErrorStatus(Dem_EventIdType EventId, Dem_EventStatusType EventStatus);

/* API dành riêng cho RoutineControl (0x31) mở khóa "ân xá" cho phép xóa lỗi Critical */
void Dem_UnlockCriticalEventClear(Dem_EventIdType EventId);
bool Dem_IsEventClearLocked(Dem_EventIdType EventId);

/* ==================================================================== */
/* API PHỤC VỤ TẦNG DCM (SID 0x14 CLEAR DTC & SID 0x19 READ DTC)        */
/* ==================================================================== */

Dem_ReturnClearDTCType Dem_ClearDTC(uint32_t dtcGroup);

uint16_t Dem_GetNumberOfDTCByStatusMask(uint8_t statusMask);
uint16_t Dem_GetDTCByStatusMask(uint8_t statusMask, uint8_t *pOutBuf, uint16_t maxLen);
uint16_t Dem_GetSupportedDTCs(uint8_t *pOutBuf, uint16_t maxLen);
bool Dem_GetDTCSnapshotRecord(uint32_t dtcCode, uint8_t recordNum, uint8_t *pOutBuf, uint16_t *pOutLen, uint16_t maxLen);

#endif /* DEM_H */
