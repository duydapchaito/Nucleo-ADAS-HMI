from .did_definitions import SID, NRC, DtcSubFunc

class UdsException(Exception):
    pass

class UdsClient:
    def __init__(self, can_tp):
        self.tp = can_tp

    def _check_nrc(self, req_sid, response: bytes):
        if not response:
            raise TimeoutError("Không nhận được dữ liệu từ ECU.")
        if response[0] == SID.NEGATIVE_RESPONSE:
            if len(response) >= 3 and response[1] == req_sid:
                nrc_code = response[2]
                nrc_desc = NRC.CODES.get(nrc_code, "Unknown NRC")
                raise UdsException(f"NRC 0x{nrc_code:02X} ({nrc_desc})")
            raise UdsException("Lỗi UDS 0x7F không xác định.")
        if response[0] != (req_sid + SID.POSITIVE_OFFSET):
            raise UdsException(
                f"Sai luồng phản hồi: Đợi 0x{req_sid + SID.POSITIVE_OFFSET:02X}, Nhận 0x{response[0]:02X}"
            )

    def tester_present(self):
        req = bytes([SID.TESTER_PRESENT, 0x00])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.TESTER_PRESENT, res)
        return res

    def session_control(self, session_type):
        req = bytes([SID.SESSION_CONTROL, session_type])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.SESSION_CONTROL, res)
        return res

    def ecu_reset(self, reset_type):
        req = bytes([SID.ECU_RESET, reset_type])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.ECU_RESET, res)
        return res

    def read_did(self, did):
        did_h = (did >> 8) & 0xFF
        did_l = did & 0xFF
        req = bytes([SID.READ_DID, did_h, did_l])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.READ_DID, res)

        if len(res) < 3:
            raise UdsException(f"Gói phản hồi 0x62 bị cụt (Chỉ nhận được {len(res)} byte).")
        if res[1] != did_h or res[2] != did_l:
            raise UdsException(f"Echo DID sai: Đợi 0x{did:04X}, Nhận 0x{(res[1]<<8)|res[2]:04X}")

        return res[3:]

    def write_did(self, did, data_bytes: bytes):
        did_h = (did >> 8) & 0xFF
        did_l = did & 0xFF
        req = bytes([SID.WRITE_DID, did_h, did_l]) + bytes(data_bytes)
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.WRITE_DID, res)
        return res

    # --- NHÓM DỊCH VỤ DEM / DTC (SID 0x14 & SID 0x19) ---

    def clear_dtc(self, dtc_group=0xFFFFFF):
        """SID 0x14: Xóa toàn bộ DTC (0xFFFFFF) hoặc xóa đích danh 1 mã DTC 24-bit"""
        req = bytes([
            SID.CLEAR_DTC,
            (dtc_group >> 16) & 0xFF,
            (dtc_group >> 8) & 0xFF,
            dtc_group & 0xFF
        ])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.CLEAR_DTC, res)
        return res

    def read_dtc_count(self, status_mask=0x09):
        """
        SID 0x19 Sub 0x01: reportNumberOfDTCByStatusMask
        Response: [0x59, 0x01, AvailMask, FormatID, Count_H, Count_L]
        """
        req = bytes([SID.READ_DTC, DtcSubFunc.REPORT_NUM_BY_STATUS_MASK, status_mask & 0xFF])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.READ_DTC, res)

        if len(res) < 6 or res[1] != DtcSubFunc.REPORT_NUM_BY_STATUS_MASK:
            raise UdsException(f"Phản hồi 0x19 01 sai định dạng ({len(res)} bytes).")

        avail_mask = res[2]
        fmt_id     = res[3]
        count      = (res[4] << 8) | res[5]
        return {"avail_mask": avail_mask, "format_id": fmt_id, "count": count}

    def _parse_dtc_list_response(self, res: bytes, expected_sub: int):
        if len(res) < 3 or res[1] != expected_sub:
            raise UdsException(f"Phản hồi 0x19 {expected_sub:02X} sai định dạng ({len(res)} bytes).")
        avail_mask = res[2]
        raw_list = res[3:]
        if len(raw_list) % 4 != 0:
            raise UdsException(f"Danh sách DTC bị lẻ byte ({len(raw_list)} bytes).")

        dtc_records = []
        for i in range(0, len(raw_list), 4):
            dtc_code = (raw_list[i] << 16) | (raw_list[i + 1] << 8) | raw_list[i + 2]
            status   = raw_list[i + 3]
            dtc_records.append((dtc_code, status))
        return avail_mask, dtc_records

    def read_dtc_by_mask(self, status_mask=0x09):
        """SID 0x19 Sub 0x02: reportDTCByStatusMask"""
        req = bytes([SID.READ_DTC, DtcSubFunc.REPORT_DTC_BY_STATUS_MASK, status_mask & 0xFF])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.READ_DTC, res)
        return self._parse_dtc_list_response(res, DtcSubFunc.REPORT_DTC_BY_STATUS_MASK)

    def read_supported_dtcs(self):
        """SID 0x19 Sub 0x0A: reportSupportedDTC (Trả về toàn bộ 6 DTC cấu hình trong ECU)"""
        req = bytes([SID.READ_DTC, DtcSubFunc.REPORT_SUPPORTED_DTCS])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.READ_DTC, res)
        return self._parse_dtc_list_response(res, DtcSubFunc.REPORT_SUPPORTED_DTCS)

    def read_dtc_snapshot(self, dtc_code: int, record_num=0x01):
        """
        SID 0x19 Sub 0x04: reportDTCSnapshotRecordByDTCNumber
        Response từ ECU:
          - Nếu chưa có Snapshot (6B): [0x59, 0x04, DTC_H, DTC_M, DTC_L, Status]
          - Nếu có Snapshot (17B):     [0x59, 0x04, DTC_H, DTC_M, DTC_L, Status,
                                        RecNum(0x01), NumIDs(0x01), DID_H(0xF1), DID_L(0xA0),
                                        Gear, Warn, MinDistHalf, ErrMask, OccurCnt, AgingCnt, ClearLocked]
        """
        req = bytes([
            SID.READ_DTC,
            DtcSubFunc.REPORT_SNAPSHOT_BY_DTC,
            (dtc_code >> 16) & 0xFF,
            (dtc_code >> 8) & 0xFF,
            dtc_code & 0xFF,
            record_num & 0xFF
        ])
        self.tp.send_payload(req)
        res = self.tp.recv_payload()
        self._check_nrc(SID.READ_DTC, res)

        if len(res) < 6 or res[1] != DtcSubFunc.REPORT_SNAPSHOT_BY_DTC:
            raise UdsException(f"Phản hồi 0x19 04 sai định dạng ({len(res)} bytes).")

        echo_dtc = (res[2] << 16) | (res[3] << 8) | res[4]
        status   = res[5]

        if len(res) == 6:
            return {
                "dtc_code": echo_dtc,
                "status": status,
                "has_snapshot": False
            }

        if len(res) < 17:
            raise UdsException(f"Gói Snapshot 0x19 04 bị thiếu byte ({len(res)}/17 bytes).")

        snap_rec_num = res[6]
        snap_did     = (res[8] << 8) | res[9]
        gear         = res[10]
        warn         = res[11]
        min_dist_cm  = res[12] * 2
        err_mask     = res[13]
        occur_cnt    = res[14]
        aging_cnt    = res[15]
        clear_locked = bool(res[16])

        return {
            "dtc_code": echo_dtc,
            "status": status,
            "has_snapshot": True,
            "record_num": snap_rec_num,
            "did": snap_did,
            "gear": gear,
            "warn": warn,
            "min_dist_cm": min_dist_cm,
            "err_mask": err_mask,
            "occur_cnt": occur_cnt,
            "aging_cnt": aging_cnt,
            "clear_locked": clear_locked,
        }