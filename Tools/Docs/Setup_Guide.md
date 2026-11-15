# Hướng Dẫn Cài Đặt Môi Trường (Setup Guide)

Dự án sử dụng Python làm ngôn ngữ phát triển cho các công cụ (Tools). Để đảm bảo không xung đột thư viện với hệ điều hành máy tính, bạn cần cài đặt trong một môi trường ảo (Virtual Environment).

## Yêu Cầu
*   Python 3.10 trở lên.
*   Đã tick chọn `Add Python to PATH` khi cài đặt.

## Bước 1: Khởi Tạo Môi Trường (Làm 1 lần duy nhất)

Mở Terminal (Command Prompt / PowerShell) và điều hướng vào thư mục `Tools`:
```bat
cd Modular_Radar_Architecture/Tools
python -m venv .venv
```

Lệnh này sẽ tạo ra một thư mục ẩn tên là `.venv` chứa bộ chạy Python độc lập.

## Bước 2: Kích Hoạt Môi Trường

**Windows:**
```bat
.\.venv\Scripts\activate
```
*(Nếu báo lỗi Execution Policy, hãy mở PowerShell bằng quyền Admin và chạy lệnh: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`)*

**Linux / macOS:**
```bash
source .venv/bin/activate
```
Khi thành công, đầu dòng lệnh sẽ hiện chữ `(.venv)`.

## Bước 3: Cài Đặt Thư Viện
Với môi trường ảo đang được kích hoạt, hãy chạy lệnh:
```bat
pip install -r requirements.txt
```
Hệ thống sẽ tải và cài đặt PyQt5 (làm giao diện), pyserial (Giao tiếp COM) và python-can (Giao tiếp module CAN).

## Bước 4: Chạy Tool
Nếu bạn dùng Windows, chỉ cần nhấp đúp vào file `run_tools.bat`. Một bảng chọn sẽ hiện ra cho phép bạn mở Gateway, Tester, hoặc mở cả hai cùng lúc cực kỳ tiện lợi.

Nếu chạy thủ công:
```bat
python gateway.py
python main_tester.py
```
