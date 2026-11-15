# Hướng Dẫn Sử Dụng: Hardware Gateway Manager (`gateway.py`)

`gateway.py` là ứng dụng nền tảng (Backbone) của bộ công cụ. Nó chịu trách nhiệm giao tiếp trực tiếp với phần cứng vật lý (Mạch STM32 qua UART, Bus CAN qua thiết bị USB-CAN như Waveshare hoặc SLCAN) và chia sẻ luồng dữ liệu đó cho toàn bộ các phần mềm khác trong hệ thống.

## 1. Tính Năng Chính

*   **Quản Lý UART (Log Stream)**: Kết nối trực tiếp vào mạch STM32 để đọc các dòng debug log thời gian thực (ví dụ từ module `Log.c` của BSW). Hỗ trợ nhận diện cổng COM tự động.
*   **Quản Lý CAN Bus (Data Stream)**: Kết nối với thiết bị bắt gói tin CAN. Hỗ trợ tốc độ baud lên tới 2 Mbps (USB) / 500 Kbps (CAN).
*   **Mock Generator (Giả lập)**: Tích hợp sẵn bộ phát dữ liệu giả lập (Mock). Không cần phần cứng thật, Gateway vẫn có thể bơm dữ liệu CAN giả tưởng (Khoảng cách, số) để test giao diện HMI hoặc Tester.
*   **Cơ Chế Lọc View (View Mode)**: Lọc và hiển thị log CAN theo 3 mức độ:
    *   *All Frames (1-Line)*: Hiển thị thu gọn tất cả ID.
    *   *COM Filter (0x300 Detail)*: Giải mã chuyên sâu bản tin trạng thái vận hành 0x300 (Cần số, 6 mắt cảm biến, lỗi hệ thống).
    *   *CanTp / UDS Filter (0x7Ex)*: Bắt và giải mã cấu trúc phân mảnh ISO 15765-2 (SF, FF, CF, FC) của luồng chẩn đoán.
*   **UDP Router**: Làm nhiệm vụ "phân phát" (Forward) gói tin. Đẩy gói `0x300` sang Port 5005 (Cho HMI) và Port 5006 (Cho Tester). Đẩy gói `0x7E8` sang Port 5006. Nhận gói từ Port 5007 và bắn xuống phần cứng.

## 2. Các Bước Vận Hành

1.  **Quét Thiết Bị**: Nhấn nút `Scan Hardware (USB / COM)` ở góc trên bên phải để phần mềm tự động nạp danh sách cổng COM hiện có.
2.  **Kết Nối UART**:
    *   Chọn cổng COM tương ứng với cổng ST-Link hoặc bộ USB-to-UART cắm vào mạch.
    *   Chọn Baudrate (chuẩn của project là `115200`).
    *   Nhấn **Connect**. Bảng log bên dưới sẽ hiện các dòng trạng thái của mạch.
3.  **Kết Nối CAN Bus**:
    *   **Iface**: Chọn `waveshare` (nếu dùng thiết bị thật), `slcan`, hoặc `mock` (nếu muốn giả lập).
    *   **Channel**: Chọn cổng COM của bộ USB-CAN.
    *   **CAN Rate**: `500000` (500 Kbps - chuẩn của project).
    *   Nhấn **Start CAN**.
4.  **Tùy Biến Hiển Thị**: Trong ô `Filter / Mode`, bạn có thể đổi chế độ lọc trực tiếp khi hệ thống đang chạy để quan sát rõ hơn luồng dữ liệu mong muốn.
