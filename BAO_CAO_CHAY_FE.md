# Báo cáo chạy giao diện QueueLess · 02/12/2026

Đã chạy bản build frontend trên Edge, dùng API thật với một cơ sở dữ liệu SQLite chứa dữ liệu giả. Các phiên admin, lễ tân, phòng khám và người bệnh chạy độc lập trên một máy.

| Mục FE | Kết quả |
| --- | --- |
| Hai máy dùng chung API | Chờ Duy Tiến chạy từ máy thứ hai. Địa chỉ localhost chỉ dùng trên máy chạy demo. |
| Admin | Đăng nhập và mở biểu mẫu ca. Lần kiểm tra trước đã tạo P102, thử trùng giờ và tải lại đúng một ca. |
| Lễ tân | Cấp phiếu Nội, chọn P101, xác nhận phân phòng. P103 không có trong lựa chọn. Mở được sơ đồ tại quầy với P102. |
| Người bệnh | Xác thực OTP thử, tự mở đúng phiếu, thấy P101. Sau khi gọi, vào khám và hoàn tất ở P102, phiếu hiển thị trạng thái tương ứng. |
| Chuyển phòng | Chuyển phiếu số 1 từ P101 sang P102 trên màn quầy. Tải lại cùng đường dẫn phiếu ở phiên người bệnh vẫn thấy P102. |
| Bàn giao | Lint toàn frontend đạt. Bản production build đã đạt trong lần kiểm tra trước và đã chạy trong lần này. Chờ Duy Tiến dựng và chạy lại. |

**Chạy lại khi demo đang mở.** Vào http://127.0.0.1:3366/login/admin với mã DEMO-ADMIN, hoặc /login/reception với DEMO-DESK. Dùng /login/room với DEMO-P102 ở phiên riêng. Cả ba dùng PIN thử 641825. Lễ tân cấp phiếu bằng số giả mới; tại /verify nhập chính số đó và mã OTP thử hiển thị. Từ quầy chuyển phiếu sang P102, rồi dùng màn phòng để gọi, bắt đầu và hoàn tất. Sơ đồ nằm tại /reception/twin và bảng hành lang tại /hall. Sau khi thiết kế lại, đã đối chiếu trên Edge: nhân viên P102 gọi phiếu #2, bảng hành lang hiện đúng số và phòng. Khi ngắt kết nối, bảng ẩn số cũ và báo lỗi; khi nối lại, số đang gọi xuất hiện lại. Khi nhân viên bắt đầu khám, bảng trở về trạng thái chờ. Sau khi hoàn tất, màn nhân viên hiện vị trí trống. Cả hai màn vừa chiều rộng 390 px.
