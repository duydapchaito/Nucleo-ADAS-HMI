# Hướng Dẫn Sử Dụng: UDS Diagnostic Tester (`main_tester.py`)

`main_tester.py` là một máy chẩn đoán (Diagnostic Tester) mô phỏng dựa trên phần mềm. Nó tuân thủ chặt chẽ tiêu chuẩn **UDS (ISO 14229)** và **DoCAN (ISO 15765-2)** để tương tác với Radar Core ECU.

Ứng dụng này **KHÔNG** giao tiếp với phần cứng. Nó lắng nghe cổng mạng ảo (UDP 5006) và gửi lệnh vào (UDP 5007) do phần mềm Gateway (`gateway.py`) quản lý.

## 1. Khu Vực Giám Sát Mạng (Link Monitor)
Nằm ở trên cùng, dải màu hiển thị tình trạng kết nối:
*   **OFFLINE (Đỏ)**: Gateway chưa mở hoặc đã tắt tính năng CAN.
*   **STANDBY (Vàng)**: Gateway đã mở mạng UDP nhưng ECU không phản hồi (Bị Timeout) hoặc chưa có lưu lượng dữ liệu.
*   **ONLINE (Xanh lá)**: Mạng thông suốt, ECU đang phản hồi tốt.

## 2. Nhóm Lệnh 1: Session & ECU Management
*   **Default Sess (10 01)**: Chuyển ECU về phiên làm việc mặc định. Tự động khóa lại Security và tắt timer bảo vệ.
*   **Extended Sess (10 03)**: Mở phiên mở rộng, cấp quyền truy cập các tính năng nâng cao (như ghi EEPROM, Routine). Kích hoạt timer bảo vệ `S3Server`.
*   **Tester Present (3E 00)**: Gửi tín hiệu "Tôi vẫn ở đây" để giữ ECU không bị rớt khỏi phiên Extended.
*   **Hard Reset (11 01)**: Lệnh tái khởi động phần cứng ECU (Warm Reboot). Sẽ làm đứt kết nối tạm thời.

## 3. Nhóm Lệnh 2: Read Data By Identifier (SID 0x22)
Đọc các gói dữ liệu có mã định danh (DID) cụ thể.
*   **0x0101 (4 HW Raw + Mask)**: Đọc giá trị raw Ticks hoặc cm trực tiếp từ 4 mắt phần cứng (Không qua lọc Kalman).
*   **0x0102 (6 Logic + Mask)**: Đọc khoảng cách đã qua xử lý hợp thể (Fusion) của 6 mắt logic (Bao gồm 2 mắt ảo).
*   **0x0103 (System Status)**: Đọc trạng thái vắn tắt (Số, Mức cảnh báo, Trạng thái lỗi tổng, Session, Security).
*   **0x0104 (Full Telemetry)**: Đọc trọn bộ toàn bộ dữ liệu xe trong 1 lệnh duy nhất. Sẽ kích hoạt cơ chế băm gói (Multi-frame) của CanTp vì dài 11 bytes.

## 4. Nhóm Lệnh 3 & 4: Diagnostic Event Manager (DEM) - 0x19 / 0x14
Quản lý bộ nhớ lỗi DTC (Diagnostic Trouble Codes).
*   **Count Faults (19 01)**: Đếm số lượng mã lỗi đang ở trạng thái ACTIVE (đang xảy ra) hoặc CONFIRMED (đã lưu lịch sử).
*   **Active / Confirmed (19 02)**: Liệt kê chi tiết mã lỗi và trạng thái của chúng (Ví dụ: `U0100-87`, `B1001-11`).
*   **Read All Supported DTCs (19 0A)**: Đọc toàn bộ danh sách các mã lỗi mà ECU này *có khả năng* hỗ trợ phát hiện.
*   **Read Freeze Frame Snapshot (19 04)**: Đọc "Dữ liệu đóng băng" (Môi trường xe, cần số, khoảng cách vật cản...) tại chính xác khoảnh khắc mã lỗi phát sinh. Yêu cầu chọn mã DTC ở ComboBox phía trên.
*   **Clear All (0xFFFFFF)**: Xóa sạch bộ nhớ lỗi (EEPROM). Lưu ý: Các lỗi dạng Critical (Safety) nếu đang bị khóa sẽ từ chối lệnh xóa này!
*   **Clear Selected DTC**: Chỉ xóa đích danh mã lỗi đang chọn trong ComboBox.
