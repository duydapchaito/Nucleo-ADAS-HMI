# Kiến Trúc Mạng UDP Nội Bộ (Localhost Router)

Để tách bạch tầng vật lý (Physical Layer) ra khỏi tầng ứng dụng (Application Layer), hệ thống sử dụng mạng UDP nội bộ `127.0.0.1` làm xương sống giao tiếp. 

Nhờ kiến trúc này, bạn có thể chạy song song nhiều giao diện (1 màn hình HMI báo khoảng cách, 1 màn hình Tester chẩn đoán) mà chỉ cần 1 mạch phần cứng và 1 cọng cáp USB.

## Sơ Đồ Định Tuyến (Routing Table)

```text
[ Hardware (Mạch STM32) ] <=== CAN Bus ===> [ Thiết bị USB-CAN (Waveshare) ]
                                                        |
                                                        v
+---------------------------------------------------------------------------------+
|                                 GATEWAY (gateway.py)                            |
| (Quản lý cổng COM, nén/giải nén khung CAN chuẩn thành dạng cấu trúc Dữ liệu UDP)|
+---------------------------------------------------------------------------------+
        | (Gửi 0x300)                    | (Gửi 0x300, 0x7E8)          ^
        |                                |                             |
        v [UDP Port 5005]                v [UDP Port 5006]             | [UDP Port 5007]
+---------------------+        +-----------------------------------+   | (Gửi 0x7E0, 0x7DF)
|   HMI DASHBOARD     |        |   UDS DIAGNOSTIC TESTER           |   |
| (Chỉ nhận hiển thị) |        | (Nhận Response, gửi UDS Request)  |---+
+---------------------+        +-----------------------------------+
```

## Cấu Trúc Khung Mạng (UDP Frame Format)

Mọi gói tin UDP truyền qua lại đều tuân thủ cấu trúc Byte như sau:

| Offset | Kích thước | Tên trường | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `0x00` | 2 Bytes | `CAN_ID` | Mã định danh chuẩn của mạng CAN (VD: `0x0300`, `0x07E0`, `0x07E8`). Bố cục Big-Endian. |
| `0x02` | 1 Byte | `DLC` | Data Length Code. Độ dài payload (0 - 8 bytes). |
| `0x03` | N Bytes | `PAYLOAD` | Dữ liệu khung CAN thực tế. Bằng đúng kích thước khai báo ở trường `DLC`. |

*Ví dụ gói gửi từ Tester (Yêu cầu đọc DID 0x0104 - 3 byte data):*
`07 E0 03 22 01 04`

## Cơ Chế Link Monitor (Probe)
*   Tester liên tục gửi gói UDP rỗng (`DLC = 0`) dài đúng 1 byte vào Port 5007 mỗi 400ms.
*   Nếu Gateway đóng cửa (Tắt phần mềm hoặc nhấn Stop CAN), hệ điều hành Windows sẽ từ chối gói UDP này và trả về lỗi ICMP (WinError 10054 `WSAECONNRESET`).
*   Nhờ đó, Tester nhận diện ngay lập tức sự cố đứt cáp hoặc mất Gateway để đổi trạng thái đèn báo thành OFFLINE (Đỏ).
