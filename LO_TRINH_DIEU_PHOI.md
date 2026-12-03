# QueueLess · Kế hoạch bàn giao trong bốn tuần

**Mục tiêu môn Quản lý dự án phần mềm.** Hai thành viên trình diễn được một lượt khám ngoại trú thông thường trên hai máy dùng chung dữ liệu giả. Admin mở ca, lễ tân cấp một phiếu và phân phòng, người bệnh theo dõi đúng phiếu đến khi khám xong. Tình huống ngoại lệ dùng để nghiệm thu là chuyển phòng trong khi người bệnh còn chờ.

## Ba use case chính

| Use case | Người thực hiện và điều kiện bắt đầu | Thao tác trên giao diện | Kết quả nghiệm thu |
| --- | --- | --- | --- |
| UC01 · Mở ca tiếp nhận | Admin đã đăng nhập, có phòng và bác sĩ mẫu | Chọn phòng, người trực, giờ mở và đóng trên màn admin | Ca hợp lệ xuất hiện ở quầy khi đến giờ. Ca trùng giờ trên cùng phòng bị từ chối và ca trước vẫn giữ nguyên. |
| UC02 · Tiếp nhận và điều phối | Lễ tân đã đăng nhập, P101 và P102 đang nhận Nội tổng quát | Cấp phiếu, gán P101, mở sơ đồ 2D; khi cần thì chọn lý do và chuyển sang P102 | Cùng một số phiếu rời hàng P101 và xuất hiện đúng một lần ở P102. P103 phục vụ Ngoại nên không xuất hiện trong lựa chọn cho phiếu Nội. |
| UC03 · Theo dõi lượt khám | Người bệnh đã được cấp phiếu và xác thực bằng số điện thoại thử gắn với lượt | Mở phiếu, xem phòng được hướng dẫn đến, xem cập nhật khi được gọi, vào khám và hoàn tất | Tải lại vẫn thấy đúng phiếu và trạng thái. Khi thử mở phiếu của người khác, API từ chối cung cấp dữ liệu. |

**Bản sao số 2D thuộc UC02.** Lễ tân mở sơ đồ từ quầy để thấy mã phòng, số chờ, tình trạng vị trí và độ mới dữ liệu. Màn nhân viên phòng hiện có cung cấp các thao tác gọi, bắt đầu và hoàn tất để cả ba use case chạy xuyên suốt. Hai thành viên có thể dùng các phiên trình duyệt riêng để đóng các vai khi demo.

## Xuất phát điểm để lập kế hoạch

Kế hoạch dựa trên mã mốc 4 tại commit `0f2214a`. Nhóm đã tạo bốn PR nối tiếp để Duy Tiến review vào `develop`. Tuần đầu cần xác nhận phiên bản tích hợp dùng chung và chạy lại luồng trên phiên bản đó. [PR mốc 1](https://github.com/vuduytien01/Hospital-Management-queueless-/pull/1) · [PR mốc 2](https://github.com/vuduytien01/Hospital-Management-queueless-/pull/2) · [PR mốc 3](https://github.com/vuduytien01/Hospital-Management-queueless-/pull/3) · [PR mốc 4](https://github.com/vuduytien01/Hospital-Management-queueless-/pull/4)

| Luồng | Tài sản dùng tiếp | Công việc còn lại cho bản nộp |
| --- | --- | --- |
| Admin | [API phòng và ca](backend/rooms_api.py) đã hỗ trợ đọc danh mục, tạo ca và chặn chồng giờ. | Đã nối [biểu mẫu mở ca](frontend/app/admin/RoomShifts.tsx) và danh sách ca theo phòng. Còn nghiệm thu trên phiên bản dùng chung với Duy Tiến. |
| Lễ tân | [Màn quầy](frontend/app/reception/page.tsx), [điều chỉnh lượt](frontend/app/reception/Exceptions.tsx) và [sơ đồ 2D](frontend/app/reception/twin/page.tsx) đã có ở mốc 2–4. | Kiểm tra trên hai máy cùng trỏ tới một API và một cơ sở dữ liệu thử. Đối chiếu hai phòng sau mỗi lần chuyển. |
| Người bệnh | [Màn phiếu](frontend/app/queue/%5Bid%5D/QueueClient.tsx) đọc trạng thái qua phiên bệnh nhân. [Màn phòng](frontend/app/doctor/room/page.tsx) đã có các thao tác vận hành. | Kiểm tra đường đi từ xác thực tới phiếu do lễ tân cấp, phòng mới sau khi chuyển và màn hoàn tất. Sửa điểm đứt nếu có. |

## Kết quả rà soát phạm vi bản nộp

- **Giữ trong demo**: mở ca, cấp và gán phiếu Nội, chuyển P101 → P102, xem phiếu đã xác thực, gọi → vào khám → hoàn tất và đối chiếu sơ đồ. Màn nhân viên phòng cung cấp ba thao tác cuối cho buổi diễn.
- **Đưa ra khỏi checklist tháng**: W và xếp hạng phòng, xét nghiệm/X-quang, đánh giá thuật toán; các kịch bản riêng cho bảng hành lang, vắng/hủy, mất mạng và dashboard phân tích. Các module đã có vẫn tra được trong lịch sử bốn PR.
- **Bằng chứng trên nhánh làm việc**: Edge với API thật đã tạo ca P102, báo trùng giờ và tải lại đúng một ca. Bộ kiểm thử SQLite đạt 60/60, gồm kiểm thử tích hợp từ admin mở ca đến bệnh nhân thấy hoàn tất và kiểm tra quyền đọc phiếu. Build frontend đạt. Các mục hai máy và bàn giao vẫn chờ thử trên môi trường chung.

## Checklist theo chuyên môn

**Bạn phụ trách frontend** của admin, lễ tân và người bệnh, gồm cả nút mở sơ đồ từ quầy. **Duy Tiến phụ trách backend và toàn bộ 2D World**, gồm dữ liệu, sự kiện và giao diện sơ đồ tại `/reception/twin`. Hai người nghiệm thu trên cùng một mã phiếu. Các ô đã đánh dấu ghi nhận kết quả thử cục bộ.

### Frontend (FE) · Ba giao diện · Bạn phụ trách · 22 giờ

- [ ] **Tuần 1 · 6 giờ.** Trỏ frontend hai máy về API chung do Duy Tiến cung cấp. Dùng các phiên đăng nhập riêng, đi từ quầy cấp phiếu tới màn người bệnh. Ghi lại bước đứt và thao tác admin còn phải làm thủ công.
- [x] **Tuần 2 · 4 giờ · Admin.** Nối biểu mẫu chọn phòng, bác sĩ và giờ trực với API tạo ca. Admin thấy ca vừa tạo khi tải lại và thấy lý do nếu chọn giờ trùng.
- [ ] **Tuần 2 · 2 giờ · Lễ tân.** Kiểm tra cấp phiếu Nội, chọn P101/P102, xác nhận phân phòng và mở sơ đồ từ quầy. P103 không xuất hiện trong lựa chọn cho phiếu Nội.
- [ ] **Tuần 2 · 2 giờ · Người bệnh.** Kiểm tra xác thực bằng số điện thoại thử rồi mở đúng phiếu lễ tân vừa cấp. Sau khi nhân viên gọi, bắt đầu khám và hoàn tất, người bệnh thấy các trạng thái tương ứng.
- [ ] **Tuần 3 · 4 giờ.** Chuyển một phiếu tại quầy từ P101 sang P102; ở phiên người bệnh, kiểm tra mã phiếu giữ nguyên, phòng đích đổi sang P102 và tải lại vẫn đúng.
- [ ] **Tuần 4 · 4 giờ.** Chạy lint và build, sửa lỗi cản trở demo, ghi hướng dẫn đăng nhập và thao tác theo ba vai trò. Bàn giao cho Duy Tiến chạy thử.

### Backend (BE) · API, dữ liệu và quyền · Duy Tiến phụ trách · 23 giờ

- [ ] **Tuần 1 · 6 giờ.** Đối chiếu bốn PR và phần mở ca admin trên nhánh mới, thống nhất với bạn commit dùng để thử. Cấu hình một API, một cơ sở dữ liệu giả dùng chung, P101/P102/P103 và tài khoản theo vai trò. Bàn giao cho bạn địa chỉ API, dữ liệu mẫu và cách xác thực.
- [x] **Tuần 2 · 3 giờ · Admin.** Thử API tạo ca với hai ca liền kề và hai ca chồng giờ. Ca hợp lệ đọc lại được; ca chồng bị từ chối mà ca cũ vẫn còn. Dùng tài khoản lễ tân thử tạo ca và kiểm tra API từ chối.
- [ ] **Tuần 2 · 3 giờ · Lễ tân.** Thử cấp phiếu, gán vào ca Nội đang mở và gán sai dịch vụ. Sau yêu cầu bị từ chối, phiếu vẫn nằm đúng hàng.
- [x] **Tuần 2 · 2 giờ · Người bệnh.** Dùng hai phiên bệnh nhân khác nhau gọi API trạng thái. Chủ phiếu đọc được; người còn lại bị từ chối kể cả khi biết ID phiếu.
- [ ] **Tuần 3 · 5 giờ.** Kiểm tra giao dịch chuyển phòng và thao tác gửi lặp. Đối chiếu lần gán hiệu lực, số phiếu và hàng đợi của hai ca. Gửi kết quả kỳ vọng cho bạn để so với giao diện.
- [ ] **Tuần 4 · 4 giờ.** Chạy lại kiểm thử, ghi commit, kết quả, lệnh dựng và nạp dữ liệu giả. Bàn giao cho bạn dựng thử trên máy thứ hai.

### 2D World · Bản sao số tại quầy · Duy Tiến phụ trách · 15 giờ

- [ ] **Tuần 1 · 4 giờ.** Đối chiếu mã phòng từ API với P101/P102/P103 trên sơ đồ. Gửi cho người làm FE đường mở sơ đồ, một mẫu trạng thái ban đầu và số chờ kỳ vọng khi chuyển một phiếu.
- [ ] **Tuần 2 · 2 giờ.** Sau khi có ca và phiếu mẫu, đối chiếu dữ liệu phòng từ API và kiểm tra thẻ phòng hiển thị đúng ca, người trực, số chờ và vị trí khám. Khi gán một phiếu vào phòng trống, số chờ tăng một và vị trí khám vẫn trống.
- [ ] **Tuần 3 · 2 giờ.** Ghi số chờ P101/P102 và phiên bản hai ca trước khi chuyển. Khi người làm FE chuyển phiếu bằng màn lễ tân, kiểm tra sơ đồ tự cập nhật: P101 giảm một, P102 tăng một. Lưu ảnh trước/sau cùng số phiếu.
- [ ] **Tuần 3 · 3 giờ.** Dùng màn nhân viên P102 để gọi, bắt đầu và hoàn tất. Đối chiếu trên sơ đồ lần lượt thấy giữ chỗ, đang khám rồi trống. Tải lại giữa lúc khám vẫn giữ đúng số phiếu và trạng thái.
- [ ] **Tuần 4 · 4 giờ.** Duy Tiến ghi nhận kết quả trên sơ đồ trong lúc người làm FE chạy luồng thường và chuyển phòng trên máy thứ hai. Lưu minh chứng sơ đồ khớp trạng thái phiếu; ghép vào báo cáo cùng số giờ thực tế và lỗi còn mở.

## Bốn mốc nghiệm thu chung

| Cuối tuần | FE | BE | 2D World | Cả nhóm | Bằng chứng để đóng mốc |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 6 giờ | 6 giờ | 4 giờ | 16 giờ | Hai máy dùng cùng phiên bản và dữ liệu. Tạo phiếu ở máy thứ nhất, tìm đúng phiếu ở máy thứ hai. |
| 2 | 8 giờ | 8 giờ | 2 giờ | 18 giờ | Admin mở ca, lễ tân gán phiếu, người bệnh theo dõi tới hoàn tất. Lưu mã phiếu và kết quả thử sai quyền. |
| 3 | 4 giờ | 5 giờ | 5 giờ | 14 giờ | Cùng một lần chuyển P101 → P102 cho kết quả khớp ở API, màn phiếu và sơ đồ, kể cả sau khi tải lại. |
| 4 | 4 giờ | 4 giờ | 4 giờ | 12 giờ | Đổi người dựng, demo trên máy thứ hai theo hướng dẫn và hoàn thành báo cáo nghiệm thu. |
| **Tổng** | **22 giờ** | **23 giờ** | **15 giờ** | **60 giờ** | **20 giờ dự phòng** nếu mỗi người dành 10 giờ/tuần trong 4 tuần. |

Ước lượng cho cả kế hoạch gồm cả các ô đã hoàn tất. Tổng phần bạn phụ trách là 22 giờ FE; Duy Tiến phụ trách 23 giờ backend và 15 giờ 2D. Tải dự kiến của Duy Tiến lần lượt là 10, 10, 10 và 8 giờ theo tuần. Cuối tuần đầu, hai người cập nhật số giờ còn lại theo kết quả thực chạy.

Nếu cuối tuần 2 luồng khám thường còn đứt, dùng giờ dự phòng cho tích hợp, quyền và dữ liệu dùng chung trước khi chỉnh giao diện. Bản nộp đạt khi UC01–UC03 đều có kết quả thực chạy trên cùng phiên bản, sơ đồ 2D khớp phiếu và buổi dựng lại trên máy thứ hai thành công.

## Phần mở rộng sau bản nộp

Giữ trong backlog phần gợi ý phòng theo thời gian chờ W và giải thích xếp hạng, hành trình xét nghiệm/X-quang rồi quay lại bác sĩ, thí nghiệm so sánh thuật toán và đánh giá tải diện rộng. Các chức năng vắng, xếp lại, hủy, bảng hành lang và tín hiệu máy phòng đã có mã để dùng tiếp. Trong bốn tuần này, nhóm ưu tiên sửa chúng khi lỗi ảnh hưởng trực tiếp đến ba use case đã chốt.

Các mã BE/FE/BS/KT, lịch sử kiểm thử mốc 0–4, bảng sự kiện và mô tả chi tiết phần mở rộng vẫn tra được trong [lộ trình gốc tại commit mốc 4](https://github.com/vuduytien01/Hospital-Management-queueless-/blob/0f2214a09edd62ac43ac3df556c597026f93831f/LO_TRINH_DIEU_PHOI.md). Theo dõi bản nộp theo bốn mốc nghiệm thu ở trên; số 33/49 thuộc phạm vi của lộ trình gốc.
