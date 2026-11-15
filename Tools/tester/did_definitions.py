class SID:
    SESSION_CONTROL = 0x10
    ECU_RESET = 0x11
    CLEAR_DTC = 0x14
    READ_DTC = 0x19
    READ_DID = 0x22
    SECURITY_ACCESS = 0x27
    WRITE_DID = 0x2E
    ROUTINE_CONTROL = 0x31
    TESTER_PRESENT = 0x3E
    
    POSITIVE_OFFSET = 0x40
    NEGATIVE_RESPONSE = 0x7F
    SUPPRESS_POS_RSP_BIT = 0x80

class Session:
    DEFAULT = 0x01
    PROGRAMMING = 0x02
    EXTENDED = 0x03

class ResetType:
    HARD = 0x01
    KEY_OFF_ON = 0x02
    SOFT = 0x03

class DID:
    DEFAULT_PARAM_TEST = 0x0100  # 4B: Đọc/ghi tham số EEPROM AT24C02
    RADAR_HW_RAW       = 0x0101  # 5B: 4 mắt Raw (FL, FR, RL, RR) + Raw ErrMask
    RADAR_LOGIC_DIST   = 0x0102  # 7B: 6 mắt Logic (FL, FC, FR, RL, RC, RR) + Logic ErrMask
    RADAR_SYS_STATUS   = 0x0103  # 5B: Gear, Warn, Error, Session, SecLevel
    RADAR_FULL_TELEM   = 0x0104  # 11B: Gear, 6 mắt Logic, Warn, Error, Session, SecLevel
    SNAPSHOT_ENV_DATA  = 0xF1A0  # 7B: Freeze Frame Snapshot DID

class DtcSubFunc:
    REPORT_NUM_BY_STATUS_MASK = 0x01
    REPORT_DTC_BY_STATUS_MASK = 0x02
    REPORT_SNAPSHOT_BY_DTC    = 0x04
    REPORT_SUPPORTED_DTCS     = 0x0A

class DtcMask:
    TEST_FAILED            = 0x01
    TEST_FAILED_THIS_CYCLE = 0x02
    PENDING_DTC            = 0x04
    CONFIRMED_DTC          = 0x08
    WARNING_INDICATOR_MIL  = 0x80
    ACTIVE_OR_CONFIRMED    = 0x09  # Lọc các lỗi đang Active (Bit 0) hoặc đã Confirmed (Bit 3)
    ALL_STATUS_BITS        = 0xFF

# Bảng tra cứu 6 mã DTC chuẩn của Radar Core ECU
DTC_CATALOG = {
    0x900111: ("B1001-11", "USS Front-Left (FL) Echo Timeout", False),
    0x900211: ("B1002-11", "USS Front-Right (FR) Echo Timeout", False),
    0x900311: ("B1003-11", "USS Rear-Left (RL) Echo Timeout", False),
    0x900411: ("B1004-11", "USS Rear-Right (RR) Echo Timeout", False),
    0xC10087: ("U0100-87", "Gear Plausibility / Glitch Fault", True),
    0xA00144: ("B2001-44", "EEPROM NvM Memory Hardware Fault", True),
}

def format_iso_dtc(dtc_val: int) -> str:
    """Chuyển đổi mã DTC 24-bit (VD: 0xC10087) sang chuẩn ISO 15031-6 (VD: U0100-87)"""
    if dtc_val in DTC_CATALOG:
        return DTC_CATALOG[dtc_val][0]
    high_byte = (dtc_val >> 16) & 0xFF
    mid_byte  = (dtc_val >> 8) & 0xFF
    ftb       = dtc_val & 0xFF
    prefix_map = {0: 'P', 1: 'C', 2: 'B', 3: 'U'}
    prefix = prefix_map[(high_byte >> 6) & 0x03]
    digit1 = (high_byte >> 4) & 0x03
    digit2 = high_byte & 0x0F
    return f"{prefix}{digit1}{digit2:X}{mid_byte:02X}-{ftb:02X}"

class NRC:
    CODES = {
        0x10: "General Reject",
        0x11: "Service Not Supported",
        0x12: "Sub-function Not Supported",
        0x13: "Incorrect Message Length Or Invalid Format",
        0x22: "Conditions Not Corrected",
        0x31: "Request Out Of Range",
        0x33: "Security Access Denied",
        0x35: "Invalid Key",
        0x36: "Exceed Number Of Attempts",
        0x72: "General Programming Failure",
        0x7F: "Service Not Supported In Active Session",
    }