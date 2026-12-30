# Odoo Access Visualizer — Tài liệu tiếng Việt

Odoo Access Visualizer là module Odoo 19 giúp quản trị viên hiểu hệ thống
phân quyền phức tạp bằng snapshot, bản đồ quan hệ và các cảnh báo có bằng
chứng. Settings Admin có thể quản lý user, group, ACL và record rule qua
list/form dialog native của Odoo; snapshot vẫn là bằng chứng audit tại thời
điểm quét.

## Module giải quyết vấn đề gì?

Khi Odoo có nhiều module, việc trả lời các câu hỏi sau thường rất khó:

- User nào đang thuộc những group nào?
- Group quản lý có kế thừa thêm quyền nào không?
- Model nào có nhiều ACL chồng chéo?
- Record rule global và group rule có tương tác đáng chú ý không?
- Một finding cụ thể xuất phát từ những record nào?

Module biến các quan hệ này thành dữ liệu có thể lọc và điều tra theo từng
bước, thay vì hiển thị toàn bộ graph dày đặc ngay khi mở màn hình.

## Tính năng chính

### Quản lý bảo mật

Settings Admin có thể mở các list/form dialog native của Odoo ngay trong
console để tạo, sửa và xóa user, group, ACL hoặc record rule. Odoo giữ nguyên
kiểm tra quyền, ràng buộc dữ liệu và xác nhận xóa. Thay đổi nguồn sẽ được phản
ánh trong snapshot sau lần rescan tiếp theo.

### Màn hình Overview

Overview là điểm bắt đầu dành cho admin:

- Số lượng object phân quyền đã lập bản đồ.
- Số lượng quan hệ giữa các object.
- Số finding cần xem xét.
- Số finding Critical có bằng chứng cấu trúc mạnh.
- Permission path: Category → Privilege → User → Group → Model → ACL → Rule → Menu.
- Ba câu hỏi khởi đầu: có rủi ro gì, ai đang kế thừa quyền, ai có thể tác động vào model.

### Explore map

Graph chỉ mở sau khi admin chọn layer hoặc nhập từ khóa tìm kiếm. Cách này
giúp bản đồ dễ đọc và tránh làm trình duyệt phải layout hàng nghìn node cùng
lúc.

- Chọn Users, Security groups, Models, Access controls, Record rules hoặc Menus.
- Tìm theo tên hiển thị, technical name hoặc module.
- Chọn node để xem source record, module và metadata.
- Panel bằng chứng liệt kê ACL, rule, group, model và menu liên quan đến node
  đang chọn; các quyền CRUD được hiển thị khi dữ liệu có sẵn.
- Graph nhỏ dùng Cytoscape.js; graph lớn dùng SVG fallback an toàn.
- Response graph giới hạn 250 node và 1.500 edge.
- Map có trọng tâm mở rộng tối đa ba hop phân quyền để việc chọn model hoặc
  group có thể hiển thị thêm ACL, record rule, group, user, menu và privilege
  liên quan mà vẫn giữ giới hạn số node/edge được render.

### Findings

Finding được phân loại theo mức độ:

- **Critical:** bằng chứng xác định hoặc cấu trúc đủ mạnh.
- **Warning:** pattern đáng chú ý cần admin kiểm tra thêm.

Các nhóm finding hiện có:

- Implied group overlap.
- ACL redundancy và ACL complexity.
- Duplicate record rule.
- Potential interaction giữa global rule và group rule.

ACL được phân tích theo cơ chế cộng dồn quyền của Odoo. Record rule động
không bị gọi là conflict chắc chắn nếu analyzer không thể chứng minh an toàn.

## Cài đặt

### Cài qua giao diện Odoo

1. Đặt thư mục cha chứa `OdooAccessViusalizer` vào `addons_path`.
2. Khởi động lại Odoo.
3. Bật developer mode nếu cần và cập nhật danh sách Apps.
4. Cài **Odoo Access Visualizer**.
5. Mở **Settings → Access Visualizer → Security Map**.

Module chỉ phụ thuộc `base` và `web`.

### Cài qua command line

```bash
python odoo-bin -c odoo.conf -d ten_database -i OdooAccessViusalizer
```

Chỉ chạy lệnh upgrade dưới đây cho database đã cài technical name
`OdooAccessViusalizer`:

```bash
python odoo-bin -c odoo.conf -d ten_database -u OdooAccessViusalizer
```

Database cũ đã cài bằng technical name `odoo_access_visualizer` cần migration
module identity riêng. Không cài hoặc upgrade theo tên mới trên database đó
trước khi migration identity, vì Odoo có thể coi đây là module thứ hai. Hãy
backup database và filestore rồi làm theo
[quy trình migration identity](docs/module-identity-migration.md).

## Bật giao diện tiếng Việt

Bản dịch nằm tại:

```text
i18n/vi.po
```

Thực hiện trong Odoo:

1. Vào **Settings → Translations → Languages**.
2. Cài ngôn ngữ **Vietnamese / Tiếng Việt** nếu database chưa có.
3. Mở menu người dùng ở góc phải và chọn ngôn ngữ **Tiếng Việt**.
4. Tải lại trang Access Visualizer.

Odoo dùng English làm fallback nếu một chuỗi chưa có bản dịch tiếng Việt.
Không sửa trực tiếp chuỗi tiếng Việt trong XML/JS; hãy cập nhật `i18n/vi.po`
để bản dịch vẫn đúng chuẩn Odoo và có thể tái sử dụng cho các ngôn ngữ khác.

## Quy trình scan

Nút **Run rescan** đưa một yêu cầu vào queue. Scheduled action của Odoo xử
lý scan ở background với các trạng thái:

```text
queued → running → completed
                 ↘ failed
```

Snapshot thành công gần nhất vẫn được giữ lại khi scan mới thất bại. Module
giữ từ 5 đến 10 snapshot thành công; mặc định là 5.

## Bảo mật

- Chỉ thành viên `base.group_system` được truy cập module.
- Scanner dùng quyền đọc có kiểm soát để xem metadata phân quyền.
- Tạo/sửa/xóa nguồn security mở list/form native Odoo trong dialog; ORM dùng
  quyền của Settings Admin đang đăng nhập và validation chuẩn.
- Thay đổi nguồn chỉ xuất hiện trong audit snapshot mới sau khi chạy rescan.
- Không đưa database dump, credential, local config hoặc security map thực tế
  vào repository public.

## Hiệu năng và giới hạn

Kiến trúc dùng snapshot để tránh quét toàn bộ security configuration trong web
request. Mục tiêu benchmark của project là khoảng 1.000 groups và 20.000
ACL/rule records với scan nền dưới 5 phút.

Graph lớn cần được điều tra theo layer hoặc search. Đây là chủ ý thiết kế:
hiển thị ít hơn nhưng hiểu được quan hệ quan trọng tốt hơn việc đổ hàng nghìn
node lên màn hình.

Chưa bao gồm:

- Phân tích Field-level security.
- Incremental realtime scan.

## Phát triển và kiểm thử

Chạy test module trên Odoo 19:

```bash
python odoo-bin -c odoo.conf -d ten_database \
  -u OdooAccessViusalizer --test-enable --stop-after-init
```

Kiểm tra bổ sung:

```bash
python -m compileall -q .
node --check static/src/js/access_visualizer_action.js
node --check static/src/js/graph_renderer.js
```

Pull request nên bao gồm test regression nếu thay đổi scanner, analyzer,
permission semantics hoặc lifecycle snapshot.

## License

Module phát hành theo MIT License. Cytoscape.js được vendored kèm license và
notice tương ứng trong `static/lib/`.
