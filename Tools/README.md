# Bộ Công Cụ Hỗ Trợ Radar Core ECU (Python Tools)

Thư mục `Tools/` chứa toàn bộ các script Python và giao diện Desktop (PyQt5) phục vụ cho việc gỡ lỗi (Debugging), giám sát (Monitoring), chẩn đoán (Diagnostics - UDS) và giả lập (Mocking) cho hệ thống Radar Core ECU.

Hệ sinh thái công cụ này được thiết kế để chạy độc lập với nhau, giao tiếp thông qua giao thức UDP nội bộ (Localhost), giúp phân tách rõ ràng luồng dữ liệu phần cứng (CAN/UART) và luồng xử lý nghiệp vụ cấp cao.

## Cấu Trúc Thư Mục

```text
Tools/
├── Docs/                     # Tài liệu hướng dẫn chi tiết cho từng công cụ
│   ├── Gateway_Manual.md     # HDSD phần mềm Gateway (gateway.py)
│   ├── Tester_Manual.md      # HDSD phần mềm UDS Diagnostic Tester (main_tester.py)
│   ├── Network_Architect.md       # Cấu trúc mạng UDP và định dạng gói tin
│   └── Setup_Guide.md        # Hướng dẫn cài đặt môi trường
├── tester/                   # Package chứa core logic của chuẩn chẩn đoán UDS
│   ├── __init__.py
│   ├── can_tp.py             # Lớp Transport Protocol (ISO 15765-2)
│   ├── did_definitions.py    # Định nghĩa hằng số (SID, DID, NRC, DTC)
│   ├── udp_adapter.py        # Card mạng ảo (UDP-to-CAN Adapter)
│   └── uds_client.py         # Lớp Client thực thi dịch vụ UDS (ISO 14229)
├── gateway.py                # Phần mềm Gateway quản lý phần cứng (UART, USB-CAN)
├── main_tester.py            # Giao diện Máy chẩn đoán UDS (Diagnostic Tester)
├── gen_clangd.py             # Script tự động tạo compile_flags.txt cho C/C++
├── requirements.txt          # Danh sách thư viện Python phụ thuộc
└── run_tools.bat             # Batch script khởi chạy nhanh ứng dụng trên Windows
```

## Luồng Giao Tiếp Hệ Thống (Kiến trúc UDP Router)

Thay vì để từng phần mềm tranh chấp quyền truy cập vào cổng COM phần cứng, **Gateway** đóng vai trò là điểm nút duy nhất kết nối với mạch STM32 và thiết bị USB-CAN. Các ứng dụng khác (Tester, HMI Dashboard) sẽ giao tiếp với Gateway qua mạng UDP nội bộ.

*   **Gateway (`gateway.py`)**: Kết nối trực tiếp mạch thật (UART/CAN). Nhận gói CAN vật lý, bọc vào UDP và đẩy đi (Broadcast). Nhận gói UDP từ các Tool khác, bóc ra và bắn xuống CAN vật lý.
*   **Diagnostic Tester (`main_tester.py`)**: Không cần biết phần cứng là gì. Chỉ mở cổng UDP để nhận PDU từ Gateway và gửi UDS Request lại cho Gateway.

**(Xem chi tiết tại [Docs/Network_Architect.md](./Docs/Network_Architect.md))**

## Bắt Đầu Nhanh

1.  Cài đặt Python (>= 3.10) và thư viện: `pip install -r requirements.txt`.
2.  Chạy file `run_tools.bat` (trên Windows) để mở bảng chọn chế độ khởi chạy.
3.  Hoặc chạy thủ công qua terminal:
    *   `python gateway.py`
    *   `python main_tester.py`
