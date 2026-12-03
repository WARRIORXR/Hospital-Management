# Lộ trình hoàn thiện hệ thống điều phối khám ngoại trú

Mục tiêu là chạy trọn một lượt tại một khu khám. Quầy cấp phiếu, chọn phòng phù hợp và theo dõi nơi người bệnh cần đến. Phòng khám gọi và xác nhận người đã vào. Nếu bác sĩ chỉ định cận lâm sàng, cùng phiếu đó đi qua các bước dịch vụ rồi quay lại bác sĩ để đóng lượt. Bản trình diễn dùng dữ liệu giả lập. Mỗi phòng có một vị trí khám trong ca.

## Bàn giao mốc 0 cho Duy Tiến review

Đã kiểm tra QueueLess tại commit `ef01731` bằng dữ liệu giả. Backend đạt 56/56 test trên SQLite, có một cảnh báo từ thư viện kiểm thử. Frontend qua lint và build production. Trong thử nghiệm trên Edge, khi phiếu #1 đang khám ở khoa Nội, màn nhân viên nhận HTTP 409 nếu gọi tiếp. Sau khi hoàn tất #1, nhân viên gọi được #2. Tải lại màn bệnh nhân và màn nhân viên đều giữ đúng trạng thái. Chi tiết chạy lại nằm ở [KT01–KT03](#mốc-0--chạy-được-code-gốc).

**Điểm nhờ review:** Giới hạn gọi theo khoa ở trên là mốc đối chiếu cho thay đổi sắp tới. Đề nghị Duy Tiến xem phạm vi BE01: tạo danh mục P101 và P102 cùng phục vụ Nội tổng quát, P103 phục vụ Ngoại. Tiêu chí nghiệm thu là nạp lại dữ liệu mẫu vẫn có đúng ba phòng và mỗi phòng tra được đúng dịch vụ. BE01 đang chờ triển khai.

## Điểm xuất phát trong Git

Cơ sở đối chiếu là [commit ef01731](https://github.com/vuduytien01/Hospital-Management-queueless-/tree/ef0173146b4584d16e98ce5009f311d8940b85f1) và báo cáo *Thiết kế hệ thống điều phối khám ngoại trú bằng bản sao số*, đặc biệt là mục 6–11 và phụ lục B–C. Bảng dưới mô tả hành vi đọc được trong mã nguồn.

| Phần | Có thể dùng tiếp | Khoảng trống cần xử lý |
| --- | --- | --- |
| Lượt và số khám | [Mô hình Patient](backend/models/patient.py) có khoa, số, ưu tiên, trạng thái và giờ tạo. [API](backend/main.py) có cấp số, gọi, vào khám, hoàn tất, bỏ qua, xếp lại. | Bản ghi hiện gắn với khoa. Cần mã lượt xuyên suốt, bước dịch vụ, lần phân phòng và thời điểm thực tế của từng thao tác. API hiện cho hoàn tất trực tiếp từ trạng thái đã gọi. |
| Phòng và ca | Có danh mục khoa, bác sĩ, [lịch OPD](backend/models/opd_schedule.py) và [cổng quản lý bệnh viện](frontend/app/hospital/page.tsx). | Lịch gắn với khoa và bác sĩ. Cần danh mục phòng vật lý, dịch vụ phòng thực hiện được, ca mở và nhân sự có mặt. |
| Màn hình và quyền | Có màn bệnh nhân, [nhân viên khám](frontend/app/doctor/page.tsx), quản lý và quản trị. Màn nhân viên lấy hàng theo khoa mỗi 4 giây. | Cần màn quầy gán phòng, hàng theo phòng, bảng gọi công cộng, quyền thao tác theo vai trò và ca. Màn quầy cần nhận sự kiện và biết lần xác nhận cuối của phòng. |
| Thời gian chờ và đo lường | API dùng hằng số 8 phút cho nhiều phép ước lượng, có thống kê trong ngày, xuất CSV và [kiểm thử API](backend/tests/test_api.py). | Cần đo thời gian thực từ bắt đầu đến kết thúc khám, ghi W tại lúc gán và đo lúc quầy nhận cập nhật. Dữ liệu lịch sử demo chưa chứng minh tác động của chính sách phân phòng. |

Đề xuất dùng Next.js, FastAPI và PostgreSQL cho lộ trình này. [Cấu hình Render](render.yaml) chạy backend Python, và [bộ kiểm thử hiện có](backend/tests/) bao phủ luồng Python. Giữ một nơi thực hiện thay đổi nghiệp vụ giúp người làm một mình dễ kiểm tra. Rust có thể được đánh giá riêng sau khi các API mới ổn định.

**Cách dùng khi làm một mình.** Mục [Đầu việc theo chuyên môn](#đầu-việc-theo-chuyên-môn) là danh sách để đánh dấu hằng ngày. Chọn một việc đã đủ điều kiện bắt đầu, làm và thử bằng ví dụ ngay trên dòng đó. Các mốc dưới đây dùng để kiểm tra cả luồng sau khi ghép các phần lại.

## Các mốc bàn giao

Làm lần lượt từ trên xuống. Mỗi ô là một việc có thể đóng riêng. Khi đạt dòng **Nghiệm thu**, lưu kết quả test hoặc ảnh hai màn hình cùng mã phiếu để lần sau tiếp tục đúng chỗ.

### 0. Ghi nhận phiên bản đang chạy

- [x] Trên môi trường dev dùng dữ liệu giả, cài thư viện theo README. Trong thư mục backend chạy `python -m pytest -q`. Trong frontend chạy `npm ci`, `npm run lint` và `npm run build`. Ghi commit, kết quả và lỗi nếu có.
- [x] Tạo hai lượt cùng khoa. Mở màn bệnh nhân và màn nhân viên, gọi một lượt, bắt đầu khám, kết thúc rồi tải lại. Ghi cách hệ thống hiện tại xử lý lượt thứ hai khi lượt đầu đang chiếm chỗ.

**Nghiệm thu.** Có kết quả chạy lại được cho chu trình hiện tại, cùng một ví dụ cụ thể về giới hạn gọi theo khoa.

### 1. Tạo ba phòng và ca mẫu

- [ ] Thêm phòng, dịch vụ, quan hệ phòng–dịch vụ và ca phòng. Tạo P101, P102 cùng làm Nội tổng quát, P103 làm Ngoại. Lưu người phụ trách, giờ mở/đóng và trạng thái nhận lượt. Chặn hai ca hoạt động chồng nhau trên cùng vị trí.
- [ ] Thêm mã lượt, bước khám đầu tiên và lịch sử phân phòng bằng migration có phiên bản. Giữ được số cũ và liên kết của màn bệnh nhân. Lượt cũ chưa biết phòng có thể để chờ phân. Cấu hình ngày làm việc theo cơ sở, mã hiện tại dùng giờ Ấn Độ.

**Nghiệm thu.** Nâng cấp được một bản sao cơ sở dữ liệu cũ. Khởi động lại vẫn thấy ba phòng, đúng dịch vụ và ca. Phiếu cũ vẫn tra được.

### 2. Chạy quầy và phòng khám bằng thao tác thủ công

- [x] Quầy có quyền tạo lượt, xác nhận dịch vụ và ưu tiên, cấp phiếu, sau đó chọn một phòng hợp lệ. Tách quyền quầy khỏi phiên bệnh nhân OTP hiện có. Gửi lại yêu cầu cấp phiếu hoặc gán phòng trả về đúng kết quả đã ghi.
- [x] Đổi hàng và quy tắc chiếm chỗ từ khoa sang ca phòng. Ghi riêng giờ gọi, giờ thực sự bắt đầu khám và giờ kết thúc. Với luồng mới, chỉ đóng bước khám thường sau khi đã vào khám. Bảng hành lang hiện số gọi và phòng. Nhân viên chỉ thao tác được phòng mình phụ trách.
- [x] Lưu dấu người thao tác và thời điểm. Trong PostgreSQL, bảo đảm một lượt chỉ có một lần gán đang hiệu lực, một vị trí chỉ giữ một người đã gọi hoặc đang khám. Thử hai yêu cầu đồng thời từ hai phiên riêng.

**Nghiệm thu.** P101 đang khám vẫn cho phép P102 gọi một người khác. P102 gọi thêm lần nữa khi đang giữ chỗ thì người kế vẫn chờ. Tải lại hai màn hình vẫn khớp. Đến đây đã có bản demo hai màn hình đầu tiên.

### 3. Xử lý ngoại lệ của ca trực

- [ ] Cho quầy chuyển người còn chờ sang phòng hợp lệ trong một giao dịch. Lưu phòng cũ, phòng mới, người chuyển, lý do và giữ giờ đăng ký gốc.
- [ ] Hỗ trợ vắng, xếp lại, hủy, tạm ngừng và hết ca. Phòng ngừng sau khi đã gán phải hiện các lượt cần quầy xử lý. Phòng ngừng trước khi xác nhận phải bị loại.
- [ ] Khi xác nhận, máy chủ kiểm tra phiên bản phòng. Với hai quầy cùng chọn từ một phiên bản cũ, quầy đến sau thấy trạng thái mới để chọn lại. Phân biệt trường hợp này với gửi lặp chính yêu cầu đã thành công.

**Nghiệm thu.** Chuyển N042 từ P101 sang P102 rồi ngắt kết nối và thử lại. Chỉ một hàng có N042 và lịch sử vẫn thể hiện đúng hai lần gán. Phòng khác dịch vụ bị từ chối cả ở máy chủ.

### 4. Dựng bản sao số trên sơ đồ 2D

- [x] Ghi sự kiện chờ phát trong cùng giao dịch với thay đổi nghiệp vụ. Khi chuyển phòng, cập nhật phiên bản cả hai phòng. Làm API lấy ảnh trạng thái và kênh SSE đẩy thay đổi tới màn quầy. Bỏ qua sự kiện trùng, tải lại ảnh trạng thái nếu thiếu phiên bản.
- [x] Mỗi phòng trên sơ đồ hiện mã, dịch vụ, người trực, trạng thái ca, chỗ trống/đã gọi/đang khám, số chờ và lần cập nhật cuối. Tách nơi được hướng dẫn đến khỏi nơi đã xác nhận có mặt.
- [x] Thử tín hiệu kết nối mỗi 15 giây và ngưỡng đánh dấu “Cần xác minh” sau 45 giây theo đề xuất trong báo cáo. Khi mạng trở lại, đối soát các thao tác thủ công trước khi xác nhận phòng sẵn sàng.

**Nghiệm thu.** Gán N042 làm số chờ tăng một. Gọi N042 làm số chờ giảm một và vị trí chuyển sang đã giữ. Rút mạng khi đang khám phải hiện dữ liệu cũ. Phát lại hoặc bỏ sót một sự kiện rồi kết nối lại vẫn khôi phục đúng trạng thái.

### 5. Gợi ý phòng có giải thích

- [ ] Lọc theo dịch vụ, ràng buộc chỉ định, ca đang nhận, nhân sự có mặt và dữ liệu còn mới. Nếu hết phòng phù hợp, giữ lượt ở quầy chờ phân.
- [ ] Tính W bằng thời gian phục vụ còn lại cộng thời lượng của những lượt đứng trước theo ưu tiên. Tính lượt đã gọi giữ chỗ đúng một lần. Ban đầu dùng thời lượng cấu hình theo dịch vụ, sau đó dùng trung vị lịch sử phòng và dịch vụ khi đủ mẫu. Lưu nguồn ước tính và W tại lúc gán.
- [ ] Xếp theo W, tiếp đến số người chờ, rồi thời gian từ lần gán gần nhất. Quầy thấy lý do và có thể chọn phòng hợp lệ khác, ghi lý do. Kiểm tra lại phiên bản tại lúc xác nhận.

**Nghiệm thu.** Dùng ví dụ của báo cáo: P101 còn 6 phút khám và có ba lượt trước, mỗi lượt 6 phút. Quầy thấy P101 khoảng 24 phút, P102 trống khoảng 0 phút, P103 khác dịch vụ. Thử tạm ngừng P102 ngay trước khi bấm xác nhận.

### 6. Hoàn thành hành trình có cận lâm sàng

- [ ] Bác sĩ tạo các bước chỉ định và quan hệ trước–sau. Mỗi bước có mã, điểm đến và trạng thái riêng. Chọn mã phiếu tại nơi tiếp nhận để ghi nhận người đã đến, thao tác lặp giữ nguyên lần xác nhận.
- [ ] Cho nhân viên cận lâm sàng ghi đã nhận, đã thực hiện và đã có kết quả. Sau lấy mẫu, phòng có thể phục vụ người kế tiếp. Nếu bác sĩ cho phép, người bệnh tiếp tục bước khác trong lúc chờ kết quả. Mỗi thời điểm chỉ xếp người vào một hàng phục vụ.
- [ ] Màn người bệnh hiện nơi tiếp theo và các bước còn chờ. Khi đủ kết quả mới hướng dẫn quay lại bác sĩ. Chỉ bác sĩ có quyền đóng lượt sau bước cuối. Quầy chỉ cần thấy trạng thái kết quả.

**Nghiệm thu.** Chạy hai ca giả lập đến khi đóng lượt: khám thông thường và N042 qua xét nghiệm, X-quang rồi quay lại. Cho kết quả xét nghiệm đến chậm, kiểm tra hệ thống giữ đúng bước còn thiếu.

### 7. Đo hiệu quả và đóng gói bản bàn giao

- [ ] Chạy A (chia luân phiên giữa các phòng đủ điều kiện) và B (gợi ý theo W) trên cùng lượt đến, ưu tiên, nhân sự, lịch phòng, thời lượng khám và hạt giống. Thử lượt đến đều, dồn đầu ca và phòng tạm ngừng giữa ca. Giữ lại cả lần B cho kết quả kém hơn.
- [ ] Báo trung vị và P90 từ đăng ký đến bắt đầu khám, số hoàn tất/hủy/vắng/còn chờ, chênh tải giữa phòng, sai số tuyệt đối trung bình của W và P95 độ trễ từ ghi sự kiện đến quầy hiển thị. Để đánh giá W, dùng thời gian thực từ **gán phòng** đến bắt đầu khám. Để đo chờ ngay tại quầy, ghi thêm giờ người bệnh đến khu lấy số.
- [ ] Bàn giao hướng dẫn dựng từ đầu, migration, bộ dữ liệu mẫu, tài khoản thử theo vai trò, kịch bản demo và kết quả kiểm thử PostgreSQL. Thử sao lưu và khôi phục trên cơ sở dữ liệu thử. Nếu thí điểm ở cơ sở thật, xác nhận sơ đồ, quyền, quy tắc ưu tiên/vắng mặt, phạm vi dữ liệu và cách vận hành khi mất mạng với người phụ trách. Cấu hình xác thực thực tế và tắt OTP debug trước khi cho người dùng thật truy cập.

**Nghiệm thu.** Một người khác dựng và chạy được hai hành trình ở mốc 6 theo hướng dẫn. Trong tập thử có 0 lượt ở đồng thời hai hàng, 0 lần phân sai dịch vụ, ít nhất 95% cập nhật đến quầy trong 2 giây trên mạng thử. Báo cáo ghi rõ điều kiện đo và kết quả thực tế. Việc kết luận giảm chờ tại bệnh viện cần số liệu quan sát tại cơ sở.

## Đầu việc theo chuyên môn

Các mã giúp tra việc cần làm trước. **BE** phụ trách API và dữ liệu, **FE** phụ trách màn hình, **BS** phụ trách thiết kế và đồng bộ bản sao số, **KT** phụ trách kiểm thử và bàn giao. Một người có thể đổi vai giữa hai việc. Nếu có đồng đội, FE có thể dựng màn hình bằng dữ liệu mẫu ngay khi hai bên thống nhất các trường.

### Mốc 0 · Chạy được code gốc

- [x] **KT01 · Chạy test backend.** Tại commit `ef01731`, 56 test đạt trên SQLite, có một cảnh báo Starlette về việc dùng `httpx` trong bộ test. Trên máy Windows này, môi trường ảo dùng SQLAlchemy 2.1.9 bản Python thuần vì Windows chặn thư viện tăng tốc. Chạy lại từ thư mục [backend](backend/) bằng `.\.venv\Scripts\python.exe -m pytest -q`.
- [x] **KT02 · Kiểm tra frontend.** Cùng commit, tại [frontend](frontend/), `npm ci` cài thành công theo lockfile, `npm run lint` đạt, `npm run build` đạt với Next.js 16.3.5. Đã dùng Node 24.22.3 và npm 11.6.2. Bản build dùng API localhost cho thử nghiệm.
- [x] **KT03 · Ghi lại giới hạn hiện tại.** Trên Edge với SQLite tạm, hai bệnh nhân giả đăng ký qua OTP vào khoa General Medicine, nhận phiếu #1 và #2. Nhân viên gọi #1 và bắt đầu khám. Bấm “Call Next Patient” lần nữa trả HTTP 409 và màn nhân viên báo “Token #1 (Demo Alpha) is still in the room. Complete or skip that visit before calling the next patient.” Sau khi nhân viên hoàn tất #1, màn bệnh nhân tải lại hiện “Visit completed”, quầy khám gọi được #2 và màn nhân viên vẫn hiện đúng người sau khi tải lại.

### Mốc 1 · Danh mục và dữ liệu phòng

- [ ] **BE01 · Tạo phòng và dịch vụ.** Sau KT03, bổ sung migration trong backend cho phòng và quan hệ phòng–dịch vụ. Tạo P101, P102 cùng phục vụ Nội tổng quát và P103 phục vụ Ngoại. Chạy nạp lại dữ liệu mẫu vẫn chỉ có ba phòng.
- [ ] **BE02 · Tạo ca phòng.** Sau BE01, liên kết ca với phòng, giờ mở/đóng và người phụ trách. Kiểm tra ca liền kề mở được và hai ca chồng giờ trên cùng vị trí bị từ chối.
- [ ] **BE03 · Đọc danh sách phòng.** Sau BE02, tạo API trả mã phòng, dịch vụ, ca và người trực. Chốt một phản hồi JSON mẫu cho FE. Khi lọc dịch vụ Nội, kết quả gồm P101 và P102.
- [ ] **BE04 · Gắn bước khám với lượt.** Sau BE01, mở rộng từ [Patient](backend/models/patient.py). Thêm bước khám đầu, lần gán và liên kết về phiếu hiện tại. Thử trên bản sao dữ liệu cũ, mở lại liên kết phiếu cũ và kiểm tra lượt chưa rõ phòng vẫn tra được.
- [ ] **BE05 · Chốt ngày cấp số.** Sau BE04, cấu hình múi giờ cơ sở và ràng buộc số phiếu theo quy ước đã chọn. Kiểm tra hai yêu cầu đồng thời và hai lượt ở hai phía nửa đêm theo giờ cơ sở.
- [ ] **FE01 · Phác màn quầy.** Dùng mẫu BE03. Bố trí ba phần trên một màn hình gồm lượt chờ phân, phòng có thể chọn và nút xác nhận. Với dữ liệu mẫu, chọn N042 thì nhìn thấy cả dịch vụ trên phiếu lẫn mã phòng sắp gán.

### Mốc 2 · Quầy phân thủ công và hai phòng gọi độc lập

- [x] **BE06 · Cấp phiếu tại quầy.** Sau BE04–05, bổ sung quyền tiếp nhận và API tạo lượt từ dịch vụ, mức ưu tiên đã xác nhận và mã yêu cầu. Gửi lại cùng yêu cầu trả cùng một phiếu. Kiểm tra luồng đăng ký OTP cũ vẫn dùng được.
- [x] **BE07 · Gán một phiếu vào một ca phòng.** Sau BE02, BE03 và BE06, kiểm tra dịch vụ, ca, quyền, phiên bản và khóa chống gửi trùng trong giao dịch. Gán N042 sang P102 thành công, thử gán sang P103 bị từ chối và số lượt trong hàng vẫn đúng.
- [x] **BE08 · Gọi người kế tiếp theo ca phòng.** Sau BE07, mở rộng logic gọi theo khoa trong [API Python](backend/main.py). Với ba lượt giả, P101 và P102 mỗi phòng gọi được một người, người thứ ba ở P102 vẫn chờ. Giữ thứ tự ưu tiên trong mỗi hàng.
- [x] **BE09 · Ghi giờ vào và kết thúc khám.** Sau BE08, ghi riêng giờ gọi, bắt đầu và kết thúc, cùng nhân viên thực hiện. Với bước khám mới, thử hoàn tất ngay khi vừa gọi phải bị từ chối. Gửi lại thao tác bắt đầu vẫn giữ giờ đầu tiên.
- [x] **BE10 · Cho mỗi màn hình đọc đúng dữ liệu.** Sau BE08, cấp dữ liệu hàng phòng cho nhân viên trong ca, trạng thái phiếu cho chủ lượt và số gọi cùng mã phòng cho hành lang. Kiểm tra bằng ba vai trò tương ứng.
- [x] **FE02 · Nối màn quầy với API.** Sau FE01, BE06–07, nối hai thao tác cấp phiếu và gán phòng. Cấp N042 nhưng chưa gán thì vẫn tìm được ở danh sách chờ phân. Gán xong mới hiện nơi cần đến.
- [x] **FE03 · Chuyển màn nhân viên sang ca phòng.** Sau BE08–10, sửa [màn nhân viên](frontend/app/doctor/page.tsx) để chọn ca được phân và thực hiện gọi, vào khám, hoàn tất. Mở hai cửa sổ P101/P102 rồi tải lại, mỗi cửa sổ vẫn hiện đúng lượt của mình.
- [x] **FE04 · Làm bảng gọi số hành lang.** Sau BE10, hiển thị số đang gọi và mã phòng bằng dữ liệu công khai. Gọi N042 ở P102 thì bảng hiện đúng hai giá trị đó.
- [x] **KT04 · Nghiệm thu bản demo đầu.** Sau FE02–04, chạy bằng hai tài khoản nhân viên và một quầy trên PostgreSQL thử nghiệm. Hai phòng gọi đồng thời được, một phòng giữ tối đa một người, tải lại vẫn đúng. Chạy lại KT01–02 để kiểm tra luồng cũ.

**Kết quả mốc 2.** Đã thử một quầy và hai tài khoản phòng trên Edge với PostgreSQL 17.12. Ba lượt được phân vào P101, P102, P102. Hai phòng gọi độc lập, bảng hành lang hiện số và phòng, tải lại giữ đúng lượt. P102 hoàn tất lượt thứ hai rồi gọi được lượt thứ ba. Bộ test API kiểm tra thêm gửi lặp, quyền theo ca, ưu tiên, phiên bản cũ, sai dịch vụ và hai phiên gọi cùng một vị trí.

**Chạy lại trên cơ sở dữ liệu thử**

1. Trong backend, cấu hình `DATABASE_URL`, khởi động FastAPI để áp dụng migration và lấy danh sách ID bác sĩ từ `GET /doctors`.
2. Chạy `python create_dispatch_user.py reception QUAY01 "Quầy tiếp nhận"`. Tạo hai tài khoản phòng bằng `python create_dispatch_user.py room PHONG101 "Phòng 101" --doctor-id ID` và lặp lại cho PHONG102 với ID bác sĩ còn lại. Nhập PIN khi được hỏi.
3. Dùng tài khoản quản lý hoặc admin tạo hai ca đang hoạt động qua `POST /rooms/P101/shifts` và `POST /rooms/P102/shifts`. Gửi `doctor_id` khớp tài khoản phòng, `starts_at` và `ends_at` có múi giờ.
4. Đặt `NEXT_PUBLIC_API_URL` trỏ tới API trước khi build frontend. Dùng các phiên trình duyệt riêng cho quầy tại `/reception` và nhân viên tại `/doctor/room`. Mở `/hall` để xem bảng công cộng. Người bệnh tra cứu qua OTP bằng số điện thoại đăng ký tại quầy.
5. Chạy `python -m pytest -q`. Để lặp ca thử đồng thời trên PostgreSQL, đặt `QUEUELESS_TEST_POSTGRES` tới database thử có quyền tạo schema, rồi chạy `python -m pytest -q tests/test_dispatch.py`. Bộ test tạo schema riêng cho mỗi lần chạy.

### Mốc 3 · Xử lý vắng mặt và chuyển phòng

- [x] **BE11 · Chuyển một lượt đang chờ.** Sau KT04, kết thúc lần gán cũ và mở lần gán mới trong cùng giao dịch. Sau chuyển P101 → P102, giữ mã phiếu, giờ đăng ký, lý do và người chuyển.
- [x] **BE12 · Xử lý vắng, xếp lại và hủy.** Sau BE09, điều chỉnh các thao tác sẵn có cho ca phòng. Đánh dấu người vừa gọi vắng phải giải phóng chỗ. Xếp lại phải ghi được người thực hiện và lý do.
- [x] **BE13 · Tạm ngừng hoặc đóng ca.** Sau BE07, cung cấp thao tác đổi trạng thái và phản hồi xung đột phiên bản. Tạm ngừng P102 trước khi quầy xác nhận phải chặn gán mới. Lượt đã gán vẫn còn để quầy xử lý.
- [x] **FE05 · Cho quầy xử lý thay đổi.** Sau BE11–13, thêm chọn phòng thay thế, nhập lý do và làm mới khi hai quầy cùng thao tác. Thử chuyển một lượt và kiểm tra nó biến mất khỏi hàng cũ.
- [x] **FE06 · Cho người trực cập nhật ca.** Sau BE12–13, thêm báo có mặt, tạm ngừng, đánh dấu vắng và xếp lại theo quyền. Khi P102 ngừng, quầy thấy được các phiếu cần xử lý.
- [x] **KT05 · Thử trùng và xung đột.** Sau FE05–06, thử gửi lại sau mất phản hồi và thử hai quầy xác nhận từ cùng một phiên bản. Trường hợp đầu trả kết quả cũ, trường hợp sau yêu cầu quầy thứ hai xem lại. Kiểm tra trực tiếp rằng mỗi lượt chỉ còn một lần gán hiệu lực.

Đối chiếu mốc 3 trên nền mốc 2 của nhóm tại commit c4aada8. Bộ kiểm thử chạy đạt 58 bài trên SQLite và 2 bài tích hợp điều phối trên PostgreSQL, gồm tình huống hai quầy chuyển cùng một phiếu. Các ca đã có trước khi nâng cấp mặc định ở trạng thái mở trong khung giờ đã cấu hình.

### Mốc 4 · Thiết kế và dựng bản sao số

- [x] **BS01 · Vẽ mặt bằng mẫu.** Có thể làm ngay sau BE01. Vẽ ba phòng và quầy, ghi mã phòng ổn định lên từng hình. Đối chiếu mỗi hình với đúng một phòng trong danh mục.
- [x] **BS02 · Vẽ các trạng thái của một phòng.** Sau BS01, phác P102 ở lúc trống, có người chờ, đã gọi giữ chỗ, đang khám và mất tín hiệu. Tách ba thông tin trên thẻ phòng gồm trạng thái ca, vị trí khám và độ mới dữ liệu. Đọc được từng trạng thái khi bỏ màu.
- [x] **BS03 · Lập bảng sự kiện.** Sau BS02 và BE11–13, ghi cho từng thao tác các giá trị trước/sau của số chờ, số đang gọi, phiên bản và phòng bị ảnh hưởng. Dùng N042 để kiểm tra rằng gán phòng chưa đồng nghĩa với người bệnh đã đến.
- [x] **BE14 · Lưu sự kiện cùng giao dịch.** Sau BS03, ghi mã sự kiện, phiên bản phòng, mã lượt và thời điểm vào hộp sự kiện chờ phát. Thử một lần chuyển thất bại giữa chừng, cả hai phòng phải giữ nguyên trạng thái.
- [x] **BE15 · Cung cấp ảnh trạng thái và luồng SSE.** Sau BE14, trả trạng thái hiện hành khi mở màn quầy và phát sự kiện mới theo quyền sau khi ghi thành công. Với cùng phiên bản, tải lại phải cho cùng số chờ và số đang gọi.
- [x] **BE16 · Ghi tín hiệu kết nối của máy phòng.** Sau BE02, lưu giờ máy chủ nhận tín hiệu, thử chu kỳ 15 giây và ngưỡng cũ 45 giây. Máy phòng đứng yên nhưng còn kết nối phải phân biệt được với máy đã mất mạng.
- [x] **FE07 · Đưa dữ liệu thật lên mặt bằng.** Sau BS02, BE15–16, ánh xạ thẻ phòng theo mã, hiện số chờ, số đang gọi và lần xác nhận cuối. So sánh P102 trên sơ đồ với cửa sổ nhân viên sau từng thao tác.
- [x] **FE08 · Khôi phục màn hình khi mất sự kiện.** Sau FE07, bỏ qua sự kiện lặp, lấy lại ảnh trạng thái khi nhảy phiên bản và hiển thị “Cần xác minh” khi quá hạn. Bật mạng lại giữa một ca đang khám phải giữ đúng người trong phòng.
- [x] **KT06 · Thử bản sao số.** Sau FE08, chạy gán → gọi → bắt đầu → hoàn tất, chuyển phòng, mất mạng và nối lại. Đối chiếu số chờ, số đang giữ chỗ và phiên bản ở từng bước. Ghi cả giờ máy chủ lưu sự kiện và giờ quầy hiển thị để đo độ trễ.

**Bảng sự kiện trên mặt bằng mẫu.** Ví dụ theo dõi phiếu N042 khi hai phòng ban đầu trống. Số chờ chỉ đếm phiếu ở trạng thái chờ trong hàng của phòng. Phiên bản dưới đây là phiên bản nghiệp vụ của ca.

| Thao tác | Phòng | Số chờ trước → sau | Vị trí trước → sau | Phiên bản |
|---|---|---|---|---|
| Cấp N042 tại quầy | Quầy | 0 → 0 tại các phòng | Trống → trống | Giữ nguyên |
| Gán P101 | P101 | 0 → 1 | Trống → trống | +1 |
| Chuyển P101 sang P102 | P101 và P102 | 1 → 0 và 0 → 1 | Cả hai vẫn trống | +1 mỗi ca |
| Gọi N042 | P102 | 1 → 0 | Trống → đã gọi giữ chỗ | +1 |
| Bắt đầu khám | P102 | 0 → 0 | Đã gọi → đang khám | +1 |
| Hoàn tất | P102 | 0 → 0 | Đang khám → trống | +1 |
| Vắng sau khi gọi | Phòng gọi | 0 → 0 | Đã gọi → trống | +1 |
| Xếp lại lượt vắng | Phòng cũ | 0 → 1 nếu ca nhận; vẫn 0 nếu quầy trả về chờ phân | Không đổi | +1 |
| Hủy lượt | Phòng đang gán, nếu có | Giảm 1 nếu đang chờ, giữ nguyên nếu đã vắng | Không đổi | +1 nếu có ca |
| Mở, ngừng, đóng ca | Phòng đổi ca | Không đổi | Không đổi | +1 |
| Tín hiệu máy phòng, xác minh lại | Phòng gửi | Không đổi | Không đổi | Giữ phiên bản ca, tăng mã sự kiện |

**KT06.** Mở bản sao số từ quầy tại `/reception/twin`. Mặt bằng mẫu đặt các phòng theo mã dọc hành lang đối diện quầy. Sự kiện chuyển phòng mang phiên bản cả hai ca. Quầy nạp lại ảnh trạng thái nhất quán sau sự kiện mới và khi kết nối lại. Mỗi máy phòng mở màn ca gửi tín hiệu mỗi 15 giây. Sau 45 giây thiếu tín hiệu, quầy hiện “Cần xác minh”; người trực đối chiếu hàng và vị trí trước khi xác nhận lại.

Trên Edge với dữ liệu mẫu đã thử gán → chuyển → gọi → bắt đầu khám → ngắt mạng máy phòng → nối lại và xác minh → hoàn tất. P102 vẫn giữ đúng số đang khám khi nối lại. Trong lần thử trên localhost, sự kiện bắt đầu khám ghi lúc 13:59:41.103 UTC và quầy nhận lúc 13:59:41.202 UTC; sự kiện hoàn tất tương ứng 14:00:23.485 và 14:00:23.590 UTC. Đây là hai mẫu độ trễ nhận dữ liệu tại trình duyệt. Bài kiểm thử API còn ép lỗi lúc ghi sự kiện chuyển phòng và kiểm tra cả hai hàng cùng phiên bản đều giữ nguyên.

### Mốc 5 · Tính và hiển thị gợi ý phòng

- [ ] **BE17 · Lọc phòng đủ điều kiện.** Sau BE13, BE15–16, lọc theo dịch vụ, chỉ định, người trực, trạng thái nhận và độ mới dữ liệu. P103 khác dịch vụ phải bị loại. Nếu hết phòng hợp lệ, phiếu vẫn chờ phân.
- [ ] **BE18 · Tính thời gian chờ W.** Sau BE09 và BE17, cộng phần còn lại của lượt đang phục vụ với các lượt đứng trước theo ưu tiên. Dùng thời lượng cấu hình khi chưa đủ lịch sử, lưu nguồn ước tính. Kiểm thử tình huống P101 là 24 phút, P102 là 0 phút và lượt vừa gọi chỉ được tính một lần.
- [ ] **BE19 · Xếp hạng và ghi quyết định.** Sau BE18, xử lý hòa theo số chờ rồi phòng lâu nhất chưa được gán. Lưu W, phòng đề xuất, phòng thực chọn và lý do. Kiểm tra lại điều kiện và phiên bản lúc ghi.
- [ ] **FE09 · Giải thích gợi ý tại quầy.** Sau BE19 và FE02, hiện phòng đứng đầu, số phút dự kiến và lý do. Cho quầy chọn phòng hợp lệ khác. Thử tạm ngừng phòng ngay trước khi bấm để thấy danh sách được cập nhật.
- [ ] **KT07 · Thử các tình huống xếp hạng.** Sau FE09, kiểm tra phòng bằng điểm, có lượt ưu tiên, đã gọi giữ chỗ, khám kéo dài và tất cả phòng ngừng nhận. Lưu kỳ vọng và kết quả từng tình huống.

### Mốc 6 · Theo dõi cận lâm sàng và quay lại bác sĩ

- [ ] **BE20 · Tạo chỉ định có nhiều bước.** Sau BE04 và BE09, cho bác sĩ thêm xét nghiệm, X-quang và quan hệ trước–sau vào cùng lượt. Hai dịch vụ có mã bước riêng nhưng tra về cùng N042.
- [ ] **BE21 · Ghi nhận các điểm đến.** Sau BE20 và BE07, tách đã đến, đã thực hiện, đang chờ kết quả và có kết quả. Ghi nhận đến hai lần giữ nguyên mốc đầu. Sau lấy mẫu, vị trí trống cho người kế dù kết quả chưa về.
- [ ] **BE22 · Quyết định bước tiếp theo và đóng lượt.** Sau BE21, cho phép đi bước khác khi chỉ định cho phép, duy trì tối đa một hàng phục vụ đang hiệu lực. Trả hướng dẫn quay lại bác sĩ sau khi đủ kết quả bắt buộc. Kiểm tra quyền bác sĩ lúc đóng lượt.
- [ ] **FE10 · Màn bác sĩ.** Sau BE20 và BE22, thêm tạo chỉ định và tiếp nhận lại. Với N042 còn thiếu kết quả, màn hình chỉ rõ bước đang chờ. Khi đủ kết quả và đã tiếp nhận lại, bác sĩ đóng được lượt.
- [ ] **FE11 · Màn cận lâm sàng.** Sau BE21, thêm các nút tiếp nhận, đã thực hiện và có kết quả theo quyền. Bấm “Đã thực hiện” giải phóng vị trí và vẫn còn tìm được bước đang chờ kết quả.
- [ ] **FE12 · Màn hành trình người bệnh.** Sau BE22, mở rộng [màn phiếu](frontend/app/queue/%5Bid%5D/QueueClient.tsx) với nơi tiếp theo, điểm đã xác nhận và bước còn chờ. Quầy xem được trạng thái sẵn sàng của kết quả, còn bảng hành lang chỉ hiện số và phòng.
- [ ] **KT08 · Chạy hai hành trình đầu cuối.** Sau FE10–12, chạy ca khám thường và ca N042 có xét nghiệm về trễ, X-quang rồi quay lại bác sĩ. Đối chiếu giờ, điểm đến và trạng thái cuối bằng cùng mã lượt.

### Mốc 7 · Đánh giá và bàn giao

- [ ] **KT09 · Chuẩn bị bộ lượt đến chung.** Sau KT07, tạo ba kịch bản đến đều, dồn đầu ca và phòng tạm ngừng. Lưu hạt giống, ưu tiên, lịch phòng và thời lượng khám để chạy lại được.
- [ ] **KT10 · So sánh hai cách phân phòng.** Sau KT09, chạy chia luân phiên và gợi ý theo W trên cùng đầu vào. Xuất trung vị/P90 thời gian từ đăng ký đến bắt đầu khám, số hoàn tất/hủy/vắng/còn chờ và chênh tải. Ghi cả kịch bản gợi ý theo W cho kết quả kém hơn.
- [ ] **KT11 · Đo độ chính xác và độ trễ.** Sau KT06 và KT10, đối chiếu W lúc gán với thời gian thực từ gán đến bắt đầu. Tính P95 độ trễ cập nhật, kiểm mục tiêu 95% trong 2 giây, 0 lượt ở hai hàng và 0 lần phân sai dịch vụ trong tập thử.
- [ ] **KT12 · Bàn giao cho người khác chạy.** Sau KT08 và KT11, dùng cơ sở dữ liệu thử để kiểm tra sao lưu/khôi phục. Đưa cho một người khác hướng dẫn cài đặt, tài khoản mẫu và hai kịch bản. Hoàn tất khi họ dựng lại được bản demo và tra được kết quả đo.

**Việc tiếp theo sau khi review mốc 4 là BE17.** Lọc phòng theo dịch vụ, ca, người trực và độ mới dữ liệu trước khi tính thời gian chờ.
