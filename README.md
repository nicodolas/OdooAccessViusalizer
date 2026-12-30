# Odoo Access Visualizer

## English

Odoo Access Visualizer is an Odoo 19 security administration console for
understanding and managing users, security groups, access control lists,
record rules, models and menus.

It creates background snapshots so a large security configuration is not
scanned inside a browser request. Findings are evidence-backed and separated
into deterministic and heuristic warnings.

The interactive map uses vendored Cytoscape.js 3.34.3 with a dependency-free
SVG fallback when the graph asset is unavailable.

### Current scope and limitations

- Odoo 19.0 only.
- Access limited to Settings administrators (`base.group_system`).
- Settings administrators can manage users, groups, ACLs and record rules from
  native Odoo list/form dialogs opened inside the console.
- Background scan and manual rescan.
- Latest successful snapshot remains visible while a new scan runs.
- Five to ten successful snapshots are retained; the default is five.
- Permission Matrix, User Inspector, Record Rule Explorer, snapshot compare,
  audit history, finding workflow, CSV and XLSX findings export are included.
- Field-level security analysis and real-time incremental scanning are not
  included.

### Installation

1. Add the parent directory containing `OdooAccessViusalizer` to `addons_path`.
2. Restart Odoo and update the Apps list.
3. Install **Odoo Access Visualizer**.
4. Open **Settings → Access Visualizer → Security Map**.

The addon technical directory is `OdooAccessViusalizer` (the repository name).
If the browser reports `Could not get content for
OdooAccessViusalizer/static/...`, verify that this technical module is installed
and its source directory is on `addons_path`. Then upgrade `OdooAccessViusalizer`
(CLI `-u OdooAccessViusalizer` or Apps → Upgrade) to rebuild assets and reload
once with `?debug=assets` for diagnosis.

The technical module name is `OdooAccessViusalizer`. Existing databases that
installed the former `odoo_access_visualizer` technical name need an explicit
database/module identity migration before switching names; do not install both
names into the same database. Do not run `-i` or `-u OdooAccessViusalizer` on a
database still registered under the former name; migrate its module identity
first, with a verified backup. Follow the [identity migration procedure](docs/module-identity-migration.md).

### Docker development

The repository includes a PostgreSQL/Odoo development stack:

```bash
docker compose up --build
```

Open `http://localhost:8069`, create a database, and install **Odoo Access
Visualizer** from Apps. The addon is mounted from the working tree so Python,
XML and OWL changes are available without rebuilding the image.
Set `POSTGRES_PASSWORD` in the environment for anything beyond local
development. If an existing `oav-db` volume was created with another password,
recreate that disposable development volume or migrate its PostgreSQL role
before restarting with the new value.

The module depends only on `base` and `web`.

### Scan lifecycle

The **Rescan** button queues a snapshot. Odoo's scheduled action processes one
queued scan in the background. The UI displays queued, running, completed and
failed states. A failed scan never replaces the latest successful snapshot.

### Findings

- **Implied group overlap:** cross-module groups share a transitive implied
  group.
- **ACL redundancy/complexity:** duplicate, structurally redundant or unusually
  dense ACL layouts. ACL permissions are additive in Odoo.
- **Record rule interaction:** duplicate rules and potential global/group rule
  interactions. Dynamic domains are warnings, not proofs of contradiction.

Every finding includes affected nodes and evidence. Update triage state in the
console, then use the native Odoo form dialog to edit the source security
record. Run a fresh scan to refresh snapshot evidence after a change.

### Analysis guarantees

- ACL results describe configured ACL evidence and additive CRUD flags.
- Record-rule domains are displayed as configured; dynamic domains, company
  context, ownership and runtime values are not evaluated by the static view.
- Deterministic findings are structurally proven from snapshot data; heuristic
  findings require administrator investigation and are never proof of a
  vulnerability.
- Effective runtime access must still be confirmed with Odoo's native access
  checks in the relevant user/company/request context.
- Management dialogs use Odoo's standard list/form views. Writes run as the
  signed-in Settings administrator through native ORM access checks and model
  validation; the auditor does not write source records with `sudo()`.

Selecting a node opens an evidence path listing related ACLs, rules, groups,
models and menus. CRUD capabilities are shown when they are available on the
selected access record.

### Performance target

The documented benchmark targets approximately 1,000 groups and 20,000
ACL/rule records, with a background scan under five minutes and a filtered
snapshot view under five seconds. The browser render budget is bounded to
2,000 nodes and 10,000 edges per response; refine filters when the budget is
exceeded.

Focused map exploration expands up to three permission hops so a model or
group selection can reveal related ACLs, record rules, groups, users, menus
and privileges while keeping the rendered result bounded.

### Development

Run the Odoo test suite with the module installed and the repository's local
configuration. The test suite covers scanner normalization, security semantics,
snapshot lifecycle, access control, retention, graph query limits and UI
states.

Do not commit local database credentials, database dumps, private configuration
or workspace-specific files to the public module repository.

Architecture and persistence details are documented in
[`docs/architecture.md`](docs/architecture.md) and
[`docs/database-design.md`](docs/database-design.md). Screenshots should be
captured from the Docker development stack after installing the addon; no
database dump or credential belongs in the repository.

## Tiếng Việt

Odoo Access Visualizer là module quản trị chỉ-đọc dành cho Odoo 19, giúp trực
quan hóa user, security group, implied group, ACL, record rule, privilege,
model và menu.

Module tạo snapshot ở background để không quét toàn bộ phân quyền trong một
web request. Các cảnh báo luôn kèm bằng chứng và được phân biệt giữa kết quả
xác định chắc chắn với heuristic warning.

Bản đồ tương tác dùng Cytoscape.js 3.34.3 được vendored trong module và có
SVG fallback không phụ thuộc thư viện khi asset graph không tải được.

### Phạm vi hiện tại và giới hạn

- Chỉ hỗ trợ Odoo 19.0.
- Chỉ Settings Administrator (`base.group_system`) được truy cập.
- Settings Admin có thể quản lý user, group, ACL và record rule ngay trong
  console qua list/form dialog chuẩn của Odoo.
- Scan nền và rescan thủ công.
- Snapshot thành công gần nhất vẫn được hiển thị khi scan mới đang chạy.
- Lưu từ năm đến mười snapshot thành công; mặc định là năm.
- Đã có Permission Matrix, User Inspector, Record Rule Explorer, so sánh
  snapshot, Audit History, finding workflow và export CSV/XLSX.
- Chưa có phân tích Field-level và scan realtime incremental.

### Cài đặt

1. Thêm thư mục cha chứa repository `OdooAccessViusalizer` vào `addons_path`.
2. Restart Odoo và cập nhật danh sách Apps.
3. Cài module **Odoo Access Visualizer**.
4. Mở **Settings → Access Visualizer → Security Map**.

Module chỉ phụ thuộc `base` và `web`.

### Đảm bảo phân tích

- ACL hiển thị bằng chứng cấu hình và CRUD additive.
- Domain record rule được hiển thị nguyên trạng; dynamic domain, company
  context, ownership và runtime values không được evaluate trong static view.
- Finding deterministic dựa trên snapshot; finding heuristic cần administrator
  điều tra và không phải bằng chứng chắc chắn của vulnerability.
- Effective runtime access phải được xác nhận bằng native access checks của Odoo
  trong đúng user/company/request context.
- Quản lý mở list/form native Odoo; thao tác ghi chạy bằng quyền user đã đăng
  nhập, qua kiểm tra access và validation của ORM, không dùng `sudo()` để ghi.

### Vòng đời scan

Nút **Rescan** đưa một snapshot vào queue. Scheduled action của Odoo xử lý
scan ở background. UI hiển thị các trạng thái queued, running, completed và
failed. Nếu scan lỗi, snapshot thành công trước đó vẫn được giữ nguyên.

### Phân tích conflict

- **Implied group overlap:** các group khác module cùng kế thừa một group
  chung.
- **ACL redundancy/complexity:** ACL trùng, ACL có thể dư thừa hoặc cấu trúc
  ACL quá dày. ACL trong Odoo có quyền cộng dồn.
- **Record rule interaction:** rule trùng và tương tác có khả năng mâu thuẫn
  giữa global/group rule. Domain động chỉ là warning, không phải kết luận chắc
  chắn.

Mỗi finding có node liên quan và bằng chứng. Khi xử lý, dùng các màn hình phân
  quyền chuẩn của Odoo.

### Mục tiêu hiệu năng

Benchmark mục tiêu khoảng 1.000 group và 20.000 ACL/rule: scan nền dưới năm
phút và mở snapshot đã lọc dưới năm giây. Mỗi response graph giới hạn 2.000
node và 10.000 edge; hãy lọc hẹp hơn khi vượt giới hạn.

### Phát triển

Chạy test Odoo với module đã cài và cấu hình local của repository. Test bao phủ
scanner, semantics phân quyền, snapshot lifecycle, security, retention, giới
hạn graph query và UI state.

Không commit credential database, database dump, config riêng tư hoặc file
chỉ dùng cho workspace vào repository public.
