import sys
import struct
import datetime
import time
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QGroupBox, QPushButton,
                             QTextEdit, QSplitter, QMessageBox, QFrame, QLabel, QComboBox)
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QTimer
from PyQt5.QtGui import QTextCursor

from tester import (CanTp, UdsClient, DID, Session, ResetType,
                    DtcMask, DTC_CATALOG, format_iso_dtc, UdsException, UdpCanAdapter)

DARK_STYLESHEET = """
QMainWindow, QWidget { background-color: #18181B; color: #E4E4E7; font-family: 'Segoe UI', sans-serif; font-size: 12px; }
QFrame#StatusBar { background-color: #1E1E24; border: 1px solid #27272A; border-radius: 6px; }
QGroupBox { border: 1px solid #3F3F46; border-radius: 6px; margin-top: 8px; font-weight: bold; color: #38BDF8; padding: 10px 8px 8px 8px; background-color: #1E1E24; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
QComboBox { background-color: #27272A; border: 1px solid #52525B; border-radius: 4px; padding: 5px 8px; color: #F4F4F5; font-weight: 600; }
QComboBox::drop-down { border: none; }
QPushButton { background-color: #27272A; border: 1px solid #52525B; border-radius: 4px; padding: 6px 8px; color: #F4F4F5; font-weight: 600; }
QPushButton:hover { background-color: #3F3F46; border-color: #71717A; }
QPushButton:pressed { background-color: #18181B; }
QPushButton:disabled { background-color: #18181B; color: #52525B; border-color: #27272A; }
QTextEdit { background-color: #09090B; border: 1px solid #27272A; border-radius: 6px; font-family: 'Consolas', monospace; font-size: 12px; padding: 8px; }
"""

GEAR_MAP = {0: 'P', 1: 'R', 2: 'N', 3: 'D'}
WARN_MAP = {0: '0 (Green)', 1: '1 (Yellow)', 2: '2 (Orange)', 3: '3 (Red)'}
SESS_MAP = {1: 'Default (0x01)', 2: 'Programming (0x02)', 3: 'Extended (0x03)'}
SEC_MAP  = {0: 'Locked (L0)', 1: 'Unlocked L1', 2: 'Unlocked L2'}


def decode_dtc_status_badges(status: int) -> str:
    """Giải mã byte StatusOfDTC chuẩn ISO 14229 thành nhãn màu trực quan"""
    if status == 0x00:
        return "<span style='color:#4ADE80;'>CLEAN (0x00)</span>"
    badges = []
    if status & DtcMask.TEST_FAILED:
        badges.append("<span style='color:#EF4444; font-weight:bold;'>ACTIVE(TF)</span>")
    if status & DtcMask.CONFIRMED_DTC:
        badges.append("<span style='color:#F59E0B; font-weight:bold;'>CONFIRMED</span>")
    elif status & DtcMask.PENDING_DTC:
        badges.append("<span style='color:#FDE047;'>PENDING</span>")
    if status & DtcMask.WARNING_INDICATOR_MIL:
        badges.append("<span style='color:#F43F5E; font-weight:bold;'>MIL_CRIT</span>")
    if not badges:
        badges.append(f"0x{status:02X}")
    return f"0x{status:02X} [" + " | ".join(badges) + "]"


class UdsWorker(QThread):
    log_sig = pyqtSignal(str)
    done_sig = pyqtSignal(bool)
    
    def __init__(self, uds_client, action_name, action_func):
        super().__init__()
        self.uds = uds_client
        self.action_name = action_name
        self.action_func = action_func
        
    def run(self):
        self.log_sig.emit(f"\n<span style='color:#F4F4F5; font-weight:bold;'>--- [CMD] {self.action_name} ---</span>")
        time.sleep(0.02)
        success = True
        try:
            self.action_func(self.uds, self.log_sig.emit)
            self.log_sig.emit(f"<span style='color:#22C55E;'><b>[OK]</b> {self.action_name} hoàn tất.</span>")
        except UdsException as e:
            self.log_sig.emit(f"<span style='color:#EF4444;'><b>[NRC ERROR]</b> {str(e)}</span>")
        except TimeoutError as e:
            success = False
            self.log_sig.emit(f"<span style='color:#F59E0B;'><b>[TIMEOUT]</b> {str(e)}</span>")
        except Exception as e:
            success = False
            self.log_sig.emit(f"<span style='color:#EF4444;'><b>[SYS ERROR]</b> {str(e)}</span>")
        finally:
            self.done_sig.emit(success)


class TesterApp(QMainWindow):
    gui_log_sig = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ISO 14229 UDS - Radar Core ECU Diagnostic Tester")
        self.resize(1220, 780)
        self.setStyleSheet(DARK_STYLESHEET)
        
        self.gui_log_sig.connect(self._safe_append_log)
        
        try:
            self.adapter = UdpCanAdapter(tx_port=5007, rx_port=5006)
        except Exception as e:
            QMessageBox.critical(self, "Lỗi Khởi Tạo Mạng", 
                                 f"Không thể mở cổng UDP 5006/5007.\nChi tiết lỗi: {e}")
            sys.exit(1)

        def tp_send_logged(can_id, data):
            hex_str = " ".join([f"{b:02X}" for b in data])
            self.gui_log_sig.emit(f"<span style='color:#F59E0B;'> [TX] 0x{can_id:03X} | {hex_str}</span>")
            self.adapter.send_frame(can_id, data)
            
        def tp_recv_logged():
            msg = self.adapter.recv_frame()
            if msg:
                hex_str = " ".join([f"{b:02X}" for b in msg['data']])
                self.gui_log_sig.emit(f"<span style='color:#38BDF8;'> [RX] 0x{msg['id']:03X} | {hex_str}</span>")
            return msg

        self.tp = CanTp(
            send_func=tp_send_logged,
            recv_func=tp_recv_logged,
            req_id=0x7E0,
            res_id=0x7E8,
            flush_func=self.adapter.clear_buffer
        )
        self.uds = UdsClient(self.tp)
        self.worker = None
        self._last_link_state = -1

        self.init_ui()

        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self._update_link_monitor)
        self.monitor_timer.start(300)

        self.gui_log_sig.emit("<span style='color:#A1A1AA;'>[*] Hệ thống Tester đã sẵn sàng. Hỗ trợ đầy đủ CanTp Multi-frame, DID 0x0101..0x0104 & DEM DTC (0x19/0x14).</span>")

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(8)

        # --- THANH TRẠNG THÁI LIVE UDP / GATEWAY MONITOR ---
        status_bar = QFrame()
        status_bar.setObjectName("StatusBar")
        status_bar.setFixedHeight(40)
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(12, 4, 12, 4)

        lbl_title = QLabel("UDS DIAGNOSTIC TESTER")
        lbl_title.setStyleSheet("color: #F4F4F5; font-weight: bold; font-size: 13px;")

        self.lbl_link_badge = QLabel("● Đang dò cổng UDP...")
        self.lbl_link_badge.setStyleSheet(
            "background-color: #27272A; color: #F59E0B; font-weight: bold; "
            "padding: 4px 10px; border-radius: 4px; font-family: 'Consolas', monospace;"
        )

        self.lbl_traffic_info = QLabel("UDP TX: 5007 | RX: 5006")
        self.lbl_traffic_info.setStyleSheet("color: #A1A1AA; font-family: 'Consolas', monospace;")

        status_layout.addWidget(lbl_title)
        status_layout.addSpacing(15)
        status_layout.addWidget(self.lbl_link_badge)
        status_layout.addStretch()
        status_layout.addWidget(self.lbl_traffic_info)
        root_layout.addWidget(status_bar)

        # --- BẢNG ĐIỀU KHIỂN BÊN TRÁI (LAYOUT GRID 2 CỘT KHOA HỌC) ---
        ctrl_panel = QWidget()
        ctrl_panel.setFixedWidth(395)
        ctrl_layout = QVBoxLayout(ctrl_panel)
        ctrl_layout.setContentsMargins(0, 0, 0, 0)
        ctrl_layout.setSpacing(6)

        # 1. Nhóm Session & ECU Reset (Grid 2x2)
        grp_sess = QGroupBox("1. Session && ECU Management (0x10 / 0x11 / 0x3E)")
        grid_sess = QGridLayout(grp_sess)
        grid_sess.setSpacing(6)

        self.btn_def = self.create_btn("Default Sess (10 01)", lambda: self.run_uds("Default Session (0x10 01)", self._act_def_sess))
        self.btn_ext = self.create_btn("Extended Sess (10 03)", lambda: self.run_uds("Extended Session (0x10 03)", self._act_ext_sess))
        self.btn_tp  = self.create_btn("Tester Present (3E 00)", lambda: self.run_uds("Tester Present (0x3E)", self._act_tp))
        self.btn_rst = self.create_btn("Hard Reset (11 01)", lambda: self.run_uds("Hard Reset ECU (0x11 01)", self._act_hard_reset))
        self.btn_rst.setStyleSheet("background-color: #7f1d1d; border-color: #991b1b;")

        grid_sess.addWidget(self.btn_def, 0, 0)
        grid_sess.addWidget(self.btn_ext, 0, 1)
        grid_sess.addWidget(self.btn_tp,  1, 0)
        grid_sess.addWidget(self.btn_rst, 1, 1)
        ctrl_layout.addWidget(grp_sess)

        # 2. Nhóm Read Data By Identifier (Grid 2x2)
        grp_read = QGroupBox("2. Read Data By Identifier (SID 0x22)")
        grid_read = QGridLayout(grp_read)
        grid_read.setSpacing(6)

        self.btn_r_0101 = self.create_btn("0x0101: 4 HW Raw + Mask", lambda: self.run_uds("Read DID 0x0101 (4 HW Raw + Mask)", self._act_read_0101))
        self.btn_r_0102 = self.create_btn("0x0102: 6 Logic + Mask", lambda: self.run_uds("Read DID 0x0102 (6 Logic + Mask)", self._act_read_0102))
        self.btn_r_0103 = self.create_btn("0x0103: System Status", lambda: self.run_uds("Read DID 0x0103 (Sys Status)", self._act_read_0103))
        self.btn_r_0104 = self.create_btn("0x0104: Full Telemetry", lambda: self.run_uds("Read DID 0x0104 (Full Telemetry)", self._act_read_0104))
        self.btn_r_0104.setStyleSheet("background-color: #1e3a8a; border-color: #3b82f6;")

        grid_read.addWidget(self.btn_r_0101, 0, 0)
        grid_read.addWidget(self.btn_r_0102, 0, 1)
        grid_read.addWidget(self.btn_r_0103, 1, 0)
        grid_read.addWidget(self.btn_r_0104, 1, 1)
        ctrl_layout.addWidget(grp_read)

        # 3. Nhóm DEM: Read DTC Information (SID 0x19)
        grp_dtc_read = QGroupBox("3. DEM - Read DTC && Snapshot (SID 0x19)")
        vbox_dtc_r = QVBoxLayout(grp_dtc_read)
        vbox_dtc_r.setSpacing(6)

        row_dtc_top = QHBoxLayout()
        row_dtc_top.setSpacing(6)
        self.btn_dtc_cnt = self.create_btn("Count Faults (19 01)", lambda: self.run_uds("Read DTC Count (0x19 01)", self._act_dtc_count))
        self.btn_dtc_act = self.create_btn("Active / Confirmed (19 02)", lambda: self.run_uds("Read Active/Confirmed DTCs (0x19 02)", self._act_dtc_by_mask))
        row_dtc_top.addWidget(self.btn_dtc_cnt)
        row_dtc_top.addWidget(self.btn_dtc_act)
        vbox_dtc_r.addLayout(row_dtc_top)

        self.btn_dtc_all = self.create_btn("Read All Supported DTCs (19 0A - Multi-Frame)", lambda: self.run_uds("Read All Supported DTCs (0x19 0A)", self._act_dtc_supported))
        self.btn_dtc_all.setStyleSheet("background-color: #064e3b; border-color: #10b981;")
        vbox_dtc_r.addWidget(self.btn_dtc_all)

        lbl_sel = QLabel("Chọn mã DTC mục tiêu (Dành cho đọc Snapshot 19 04 && Xóa lẻ 14):")
        lbl_sel.setStyleSheet("color: #A1A1AA; font-weight: normal; font-size: 11px; margin-top: 2px;")
        vbox_dtc_r.addWidget(lbl_sel)

        self.dtc_combo = QComboBox()
        for code, (iso_str, desc, is_crit) in DTC_CATALOG.items():
            tag = "[CRIT-LOCK]" if is_crit else "[SENSOR]"
            self.dtc_combo.addItem(f"{iso_str} (0x{code:06X}) - {tag} {desc}", code)
        vbox_dtc_r.addWidget(self.dtc_combo)

        self.btn_dtc_snap = self.create_btn("Read Freeze Frame Snapshot (19 04 - DID 0xF1A0)", lambda: self.run_uds("Read DTC Snapshot (0x19 04)", self._act_dtc_snapshot))
        self.btn_dtc_snap.setStyleSheet("background-color: #3b0764; border-color: #9333ea; color: #f3e8ff;")
        vbox_dtc_r.addWidget(self.btn_dtc_snap)
        ctrl_layout.addWidget(grp_dtc_read)

        # 4. Nhóm DEM: Clear Diagnostic Information (SID 0x14)
        grp_dtc_clr = QGroupBox("4. DEM - Clear Diagnostic Info (SID 0x14)")
        hbox_dtc_c = QHBoxLayout(grp_dtc_clr)
        hbox_dtc_c.setSpacing(6)

        self.btn_clr_all = self.create_btn("Clear All (0xFFFFFF)", lambda: self.run_uds("Clear All DTCs (0x14 FFFFFF)", self._act_clear_all_dtc))
        self.btn_clr_all.setStyleSheet("background-color: #78350f; border-color: #d97706; color: #fef3c7;")

        self.btn_clr_one = self.create_btn("Clear Selected DTC", lambda: self.run_uds("Clear Selected DTC (0x14)", self._act_clear_selected_dtc))
        self.btn_clr_one.setStyleSheet("background-color: #7f1d1d; border-color: #dc2626; color: #fecaca;")

        hbox_dtc_c.addWidget(self.btn_clr_all)
        hbox_dtc_c.addWidget(self.btn_clr_one)
        ctrl_layout.addWidget(grp_dtc_clr)

        ctrl_layout.addStretch()

        # Nút Clear Log
        self.btn_clear = QPushButton("Clear Console Log")
        self.btn_clear.setStyleSheet("background-color: #27272A; border: 1px solid #52525B; color: #A1A1AA;")
        self.btn_clear.clicked.connect(lambda: self.log_view.clear())
        ctrl_layout.addWidget(self.btn_clear)

        # Khung Log bên phải
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(ctrl_panel)
        splitter.addWidget(self.log_view)
        splitter.setSizes([395, 825])
        root_layout.addWidget(splitter, 1)

    def _update_link_monitor(self):
        state, fps, ago = self.adapter.get_link_health()

        if state == 0:
            self.lbl_link_badge.setText("OFFLINE: Gateway CAN Stopped (UDP 5007 Closed)")
            self.lbl_link_badge.setStyleSheet(
                "background-color: #450A0A; color: #FCA5A5; border: 1px solid #DC2626; "
                "font-weight: bold; padding: 4px 10px; border-radius: 4px; font-family: 'Consolas', monospace;"
            )
            self.lbl_traffic_info.setText("Traffic: 0 fps | Hãy bật 'Start CAN' trên Gateway")
            if self._last_link_state not in (-1, 0):
                self.gui_log_sig.emit("<span style='color:#EF4444;'>[!] Phát hiện Gateway ngắt cổng UDP 5007 (Stop CAN). Đang chờ kết nối lại...</span>")

        elif state == 1:
            status_txt = "STANDBY: Gateway Ready (Last Cmd Timeout)" if self.adapter.last_uds_timeout else "● STANDBY: Gateway UDP Ready (Idle)"
            self.lbl_link_badge.setText(status_txt)
            self.lbl_link_badge.setStyleSheet(
                "background-color: #422006; color: #FDE047; border: 1px solid #D97706; "
                "font-weight: bold; padding: 4px 10px; border-radius: 4px; font-family: 'Consolas', monospace;"
            )
            ago_str = f"{ago:.1f}s ago" if ago < 900 else "No RX yet"
            self.lbl_traffic_info.setText(f"UDP 5006/5007: OPEN | Last RX: {ago_str}")
            if self._last_link_state == 0:
                self.gui_log_sig.emit("<span style='color:#22C55E;'>[*] Cổng UDP 5007 trên Gateway đã mở lại! Sẵn sàng gửi lệnh UDS.</span>")

        else:
            self.lbl_link_badge.setText("ONLINE: UDP & ECU Link Active")
            self.lbl_link_badge.setStyleSheet(
                "background-color: #052E16; color: #4ADE80; border: 1px solid #16A34A; "
                "font-weight: bold; padding: 4px 10px; border-radius: 4px; font-family: 'Consolas', monospace;"
            )
            self.lbl_traffic_info.setText(f"Rate: {fps} pkt/s | Last RX: {ago:.1f}s ago")
            if self._last_link_state == 0:
                self.gui_log_sig.emit("<span style='color:#22C55E;'>[*] Kết nối UDP & ECU đã khôi phục hoàn toàn!</span>")

        self._last_link_state = state

    def create_btn(self, text, callback):
        btn = QPushButton(text)
        btn.clicked.connect(callback)
        return btn

    def _safe_append_log(self, text):
        if text.startswith("\n"):
            self.log_view.append("")
            text = text[1:]
            
        t = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.log_view.append(f"<span style='color:#52525B;'>[{t}]</span> {text}")
        self.log_view.moveCursor(QTextCursor.End)

    def set_buttons_enabled(self, enabled):
        for btn in self.findChildren(QPushButton):
            if btn != self.btn_clear:
                btn.setEnabled(enabled)

    def _on_worker_done(self, success):
        if not success:
            self.adapter.last_uds_timeout = True
        self.set_buttons_enabled(True)
        self._update_link_monitor()

    def run_uds(self, name, func):
        if self.worker is not None and self.worker.isRunning():
            return
        self.set_buttons_enabled(False)
        self.worker = UdsWorker(self.uds, name, func)
        self.worker.log_sig.connect(self.gui_log_sig.emit)
        self.worker.done_sig.connect(self._on_worker_done)
        self.worker.start()

    # =========================================================================
    # ĐỊNH NGHĨA CÁC HÀM XỬ LÝ DỊCH VỤ UDS (0x10, 0x11, 0x3E, 0x22, 0x19, 0x14)
    # =========================================================================
    
    def _act_hard_reset(self, uds, log):
        uds.ecu_reset(ResetType.HARD)
        log("   └─> ECU đang tiến hành Reset phần cứng (Delay 50ms)...")

    def _act_tp(self, uds, log):
        uds.tester_present()

    def _act_ext_sess(self, uds, log):
        uds.session_control(Session.EXTENDED)

    def _act_def_sess(self, uds, log):
        uds.session_control(Session.DEFAULT)

    def _act_read_0101(self, uds, log):
        data = uds.read_did(DID.RADAR_HW_RAW)
        if len(data) == 5:
            fl, fr, rl, rr = [x * 2 for x in data[0:4]]
            raw_mask = data[4]
            log(f"   └─> 4 Mắt Raw (cm): FL={fl}, FR={fr}, RL={rl}, RR={rr}")
            log(f"   └─> Raw ErrMask: <b>0x{raw_mask:02X}</b> (Bit 0..3: {raw_mask & 0x0F:04b}b)")
        else:
            log(f"   └─> [LỖI] Kích thước DID 0x0101 sai: Nhận {len(data)} bytes, đợi 5 bytes.")

    def _act_read_0102(self, uds, log):
        data = uds.read_did(DID.RADAR_LOGIC_DIST)
        if len(data) != 7:
            log(f"   └─> [LỖI] Kích thước DID 0x0102 sai: Nhận {len(data)} bytes, đợi 7 bytes.")
            return
        fl, fc, fr, rl, rc, rr = [x * 2 for x in data[0:6]]
        logic_mask = data[6]
        log(f"   └─> Logic Trước (cm): FL={fl} | FC(Ảo)={fc} | FR={fr}")
        log(f"   └─> Logic Sau   (cm): RL={rl} | RC(Ảo)={rc} | RR={rr}")
        log(f"   └─> Logic ErrMask: <b>0x{logic_mask:02X}</b> (Bit 0..5: {logic_mask & 0x3F:06b}b)")

    def _act_read_0103(self, uds, log):
        data = uds.read_did(DID.RADAR_SYS_STATUS)
        if len(data) != 5:
            log(f"   └─> [LỖI] Kích thước DID 0x0103 sai: Nhận {len(data)} bytes, đợi 5 bytes.")
            return
        gear, warn, err, sess, sec = struct.unpack(">BBBBB", data)
        log(f"   └─> Gear: <b>{GEAR_MAP.get(gear, f'?({gear})')}</b> | Warn: {WARN_MAP.get(warn, str(warn))} | ErrMask: 0x{err:02X}")
        log(f"   └─> Session: {SESS_MAP.get(sess, f'0x{sess:02X}')} | Security: {SEC_MAP.get(sec, f'0x{sec:02X}')}")

    def _act_read_0104(self, uds, log):
        data = uds.read_did(DID.RADAR_FULL_TELEM)
        if len(data) != 11:
            log(f"   └─> [LỖI] Kích thước DID 0x0104 sai: Nhận {len(data)} bytes, đợi 11 bytes.")
            return

        gear = data[0]
        fl, fc, fr, rl, rc, rr = [x * 2 for x in data[1:7]]
        warn, err, sess, sec = data[7:11]
        
        log(f"   └─> Gear: <b>{GEAR_MAP.get(gear, f'?({gear})')}</b> | Warn: {WARN_MAP.get(warn, str(warn))} | ErrMask: 0x{err:02X}")
        log(f"   └─> Khoảng cách (cm): [Front: FL={fl}, FC={fc}, FR={fr}] - [Rear: RL={rl}, RC={rc}, RR={rr}]")
        log(f"   └─> Session: {SESS_MAP.get(sess, f'0x{sess:02X}')} | Security: {SEC_MAP.get(sec, f'0x{sec:02X}')}")

    # --- CÁC HÀM XỬ LÝ DEM / DTC (0x19 & 0x14) ---

    def _act_dtc_count(self, uds, log):
        info = uds.read_dtc_count(DtcMask.ACTIVE_OR_CONFIRMED)
        cnt = info["count"]
        color = "#EF4444" if cnt > 0 else "#4ADE80"
        log(f"   └─> AvailMask: 0x{info['avail_mask']:02X} | Format: ISO-14229 (0x{info['format_id']:02X})")
        log(f"   └─> Số lượng DTC Active/Confirmed (Mask 0x09): <b style='color:{color};'>{cnt} lỗi</b>")

    def _print_dtc_records(self, records, avail_mask, log, title):
        log(f"   └─> <b>{title}</b> (AvailMask: 0x{avail_mask:02X}, Tổng: {len(records)} mã):")
        if not records:
            log("       <span style='color:#4ADE80;'>Hệ thống sạch lỗi hoàn toàn (0 DTC).</span>")
            return
        for idx, (dtc_code, status) in enumerate(records, 1):
            iso_str = format_iso_dtc(dtc_code)
            desc = DTC_CATALOG.get(dtc_code, (iso_str, "Unknown Fault", False))[1]
            badge_str = decode_dtc_status_badges(status)
            log(f"       [{idx}] <b>{iso_str}</b> (0x{dtc_code:06X}) - {desc} ➔ {badge_str}")

    def _act_dtc_by_mask(self, uds, log):
        avail_mask, records = uds.read_dtc_by_mask(DtcMask.ACTIVE_OR_CONFIRMED)
        self._print_dtc_records(records, avail_mask, log, "Danh sách DTC Đang Lỗi / Lưu Lịch Sử (Mask 0x09)")

    def _act_dtc_supported(self, uds, log):
        avail_mask, records = uds.read_supported_dtcs()
        self._print_dtc_records(records, avail_mask, log, "Bảng Tổng Hợp 6 Mã DTC Hỗ Trợ Trong ECU (0x19 0A)")

    def _act_dtc_snapshot(self, uds, log):
        dtc_code = self.dtc_combo.currentData()
        iso_str = format_iso_dtc(dtc_code)
        snap = uds.read_dtc_snapshot(dtc_code, record_num=0x01)

        badge_str = decode_dtc_status_badges(snap["status"])
        log(f"   └─> Mã DTC: <b>{iso_str}</b> (0x{snap['dtc_code']:06X}) | Status: {badge_str}")

        if not snap["has_snapshot"]:
            log("   └─> <span style='color:#A1A1AA;'>ℹ Mã DTC này chưa từng phát sinh lỗi nên chưa có dữ liệu đóng băng (Freeze Frame).</span>")
            return

        lock_str = (
            "<span style='color:#EF4444; font-weight:bold;'>LOCKED (Chặn xóa 0x14 - Bắt buộc chạy Routine 0x31)</span>"
            if snap["clear_locked"]
            else "<span style='color:#4ADE80;'>UNLOCKED (Cho phép xóa bằng 0x14)</span>"
        )
        g_char = GEAR_MAP.get(snap["gear"], f"?({snap['gear']})")
        w_str  = WARN_MAP.get(snap["warn"], str(snap["warn"]))

        log(f"   ├─> <b>[Freeze Frame Record #{snap['record_num']:02d} | DID 0x{snap['did']:04X}]</b>:")
        log(f"   │   • Cần số lúc lỗi: <b>{g_char}</b> | Mức cảnh báo: <b>{w_str}</b> | Vật cản gần nhất: <b>{snap['min_dist_cm']} cm</b>")
        log(f"   │   • System ErrMask lúc lỗi: <b>0x{snap['err_mask']:02X}</b> (Sens6: {snap['err_mask'] & 0x3F:06b}b, GearBits: {(snap['err_mask'] >> 6) & 0x03:02b}b)")
        log(f"   │   • Số lần xảy ra lỗi (Occur): <b>{snap['occur_cnt']} lần</b> | Bộ đếm Aging: <b>{snap['aging_cnt']}/40 chu kỳ</b>")
        log(f"   └─> • Trạng thái khóa xóa: {lock_str}")

    def _act_clear_all_dtc(self, uds, log):
        uds.clear_dtc(0xFFFFFF)
        log("   └─> Đã gửi lệnh xóa toàn bộ DTC (0xFFFFFF).")
        log("   └─> <span style='color:#A1A1AA;'>Lưu ý: Các lỗi cảm biến đã được xóa sạch, nhưng lỗi Cần số Critical (U0100-87) nếu đang bị khóa sẽ vẫn được DEM giữ lại!</span>")

    def _act_clear_selected_dtc(self, uds, log):
        dtc_code = self.dtc_combo.currentData()
        iso_str  = format_iso_dtc(dtc_code)
        uds.clear_dtc(dtc_code)
        log(f"   └─> Đã xóa thành công mã lỗi đích danh <b>{iso_str}</b> (0x{dtc_code:06X}) khỏi bộ nhớ EEPROM!")

    def closeEvent(self, event):
        self.adapter.close()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TesterApp()
    window.show()
    sys.exit(app.exec_())