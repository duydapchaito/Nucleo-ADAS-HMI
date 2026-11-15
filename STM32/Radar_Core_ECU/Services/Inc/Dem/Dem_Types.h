/**
 * @file    Dem_Types.h
 * @brief   Định nghĩa kiểu dữ liệu, mã DTC, Status Mask và cấu trúc NvM cho AUTOSAR DEM.
 */

#ifndef DEM_TYPES_H
#define DEM_TYPES_H

#include <stdint.h>
#include <stdbool.h>

/* ==================================================================== */
/* BITMASK TRẠNG THÁI DTC CHUẨN ISO 14229 (STATUS OF DTC - 1 BYTE)      */
/* ==================================================================== */
#define DEM_DTC_STATUS_TEST_FAILED                  0x01U   /**< Bit 0: Lỗi đang hiện hữu ngay lúc này */
#define DEM_DTC_STATUS_TEST_FAILED_THIS_OP_CYCLE    0x02U   /**< Bit 1: Đã từng lỗi trong chu kỳ vận hành này */
#define DEM_DTC_STATUS_PENDING_DTC                  0x04U   /**< Bit 2: Lỗi đang chờ xác nhận */
#define DEM_DTC_STATUS_CONFIRMED_DTC                0x08U   /**< Bit 3: Lỗi đã xác nhận và lưu vào EEPROM */
#define DEM_DTC_STATUS_TEST_NOT_COMPLETED_SINCE_CLR 0x10U   /**< Bit 4: Chưa test xong từ lần xóa cuối */
#define DEM_DTC_STATUS_TEST_FAILED_SINCE_LAST_CLR   0x20U   /**< Bit 5: Đã từng lỗi từ lần xóa cuối */
#define DEM_DTC_STATUS_TEST_NOT_COMPLETED_THIS_OP   0x40U   /**< Bit 6: Chưa test xong ở chu kỳ này */
#define DEM_DTC_STATUS_WARNING_INDICATOR_REQUESTED  0x80U   /**< Bit 7: Yêu cầu bật đèn cảnh báo (MIL) */

/* Mặt nạ các bit trạng thái được ECU hỗ trợ báo cáo qua SID 0x19 */
#define DEM_DTC_STATUS_AVAILABILITY_MASK            0x8FU

/* ==================================================================== */
/* THÔNG SỐ CẤU HÌNH DEBOUNCE, AGING & SNAPSHOT                         */
/* ==================================================================== */
#define DEM_AGING_THRESHOLD_CYCLES                  40U     /**< Đủ 40 chu kỳ sạch lỗi sẽ tự động xóa DTC cảm biến */
#define DEM_SNAPSHOT_DID_ENV_DATA                   0xF1A0U /**< Mã DID của Freeze Frame Snapshot */
#define DEM_DTC_GROUP_ALL_DTCS                      0xFFFFFFU

/** @brief Danh mục các sự kiện chẩn đoán (Diagnostic Event IDs) trong hệ thống */
typedef enum {
    DEM_EVENT_ID_USS_FL_TIMEOUT = 0U,   /**< B1001-11 (0x900111): Mất xung Echo cảm biến Trước-Trái */
    DEM_EVENT_ID_USS_FR_TIMEOUT = 1U,   /**< B1002-11 (0x900211): Mất xung Echo cảm biến Trước-Phải */
    DEM_EVENT_ID_USS_RL_TIMEOUT = 2U,   /**< B1003-11 (0x900311): Mất xung Echo cảm biến Sau-Trái */
    DEM_EVENT_ID_USS_RR_TIMEOUT = 3U,   /**< B1004-11 (0x900411): Mất xung Echo cảm biến Sau-Phải */
    DEM_EVENT_ID_GEAR_FAULT     = 4U,   /**< U0100-87 (0xC10087): Lỗi cần số nhảy bậc / ngoài dải (Critical) */
    DEM_EVENT_ID_EEPROM_FAULT   = 5U,   /**< B2001-44 (0xA00144): Lỗi bộ nhớ EEPROM AT24C02 (Critical) */
    DEM_EVENT_ID_MAX            = 6U
} Dem_EventIdType;

/** @brief Trạng thái báo cáo sự kiện từ SWC / BSW gửi vào DEM */
typedef enum {
    DEM_EVENT_STATUS_PASSED     = 0U,
    DEM_EVENT_STATUS_FAILED     = 1U,
    DEM_EVENT_STATUS_PREPASSED  = 2U,
    DEM_EVENT_STATUS_PREFAILED  = 3U
} Dem_EventStatusType;

/** @brief Kết quả trả về khi thực thi lệnh xóa DTC (SID 0x14) */
typedef enum {
    DEM_CLEAR_OK                = 0U,   /**< Xóa DTC thành công */
    DEM_CLEAR_WRONG_DTC         = 1U,   /**< Mã DTC yêu cầu xóa không tồn tại (NRC 0x31) */
    DEM_CLEAR_LOCKED_BY_ROUTINE = 2U,   /**< Lỗi Critical đang bị khóa, bắt buộc qua Routine 0x31 (NRC 0x22) */
    DEM_CLEAR_MEMORY_ERROR      = 3U    /**< Lỗi ghi EEPROM khi xóa (NRC 0x72) */
} Dem_ReturnClearDTCType;

/** @brief Cấu trúc dữ liệu đóng băng (Freeze Frame Snapshot) lưu ngữ cảnh xe lúc xảy ra lỗi */
typedef struct {
    uint8_t gear;           /**< Vị trí cần số lúc lỗi (0:P, 1:R, 2:N, 3:D) */
    uint8_t warnLevel;      /**< Mức cảnh báo lúc lỗi (0..3) */
    uint8_t minDistHalf;    /**< Khoảng cách vật cản gần nhất (Scale 0.5x: 1 LSB = 2cm) */
    uint8_t errMask;        /**< Bitmask lỗi toàn hệ thống tại thời điểm chụp */
} Dem_SnapshotDataType;

#endif /* DEM_TYPES_H */
