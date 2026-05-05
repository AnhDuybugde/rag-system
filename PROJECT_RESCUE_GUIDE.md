# 🦞 RAG & NotebookLM-Clone Engineering Guide (Advanced Skills)

Tài liệu này được nâng cấp chuyên sâu dựa trên kiến trúc của `claw-code` và điều chỉnh riêng cho dự án của bạn: **Hệ thống Ingest PPTX/PDF -> Xử lý RAG -> Chat UI kiểu NotebookLM**.

Dưới đây là bộ "Skills" (Chiến lược & Kỹ thuật) cực kỳ chi tiết ở từng giai đoạn để giải quyết triệt để các vấn đề RAG kém, lấy sai thông tin, và Web load chậm.

---

## GIAI ĐOẠN 1: XỬ LÝ DỮ LIỆU ĐẦU VÀO (INGESTION & PARSING)
*Đặc thù: Xử lý PPTX/PPT và PDF.*

### Skill 1.1: Trích xuất nhận thức cấu trúc (Layout-Aware Extraction)
- **Vấn đề:** PDF và PPTX không phải là một luồng text tuyến tính. Nếu chỉ rút text thô (như cách dùng PyPDF2 hay `python-pptx` cơ bản), bạn sẽ trộn lẫn tiêu đề, nội dung, footer, và text trong biểu đồ thành một đống lộn xộn.
- **Giải pháp (Lấy cảm hứng từ `pdf_extract.rs` của Claw Code):**
  - **Với PPTX:** Đừng chỉ rút text. Hãy trích xuất theo phân cấp: `Slide Title -> Subtitle -> Bullet points -> Speaker Notes`. 
  - **Lưu ý Speaker Notes:** Thông tin quý giá nhất của bài giảng thường nằm ở phần Note của người thuyết trình. Bắt buộc phải trích xuất phần này.
  - **Bảo toàn định dạng:** Chuyển đổi nội dung slide thành **Markdown** ngay tại bước này (ví dụ: dùng bảng Markdown cho table trong PPTX). Dữ liệu dạng Markdown giúp LLM hiểu cấu trúc tốt hơn 40% so với text thô.

### Skill 1.2: Xử lý Hình ảnh trong Slide (Visual Context)
- **Vấn đề:** PPTX học tập chứa rất nhiều sơ đồ. Rút text sẽ mất hoàn toàn thông tin sơ đồ.
- **Giải pháp:** Sử dụng mô hình VLM (Vision-Language Model như Claude 3.5 Sonnet hoặc GPT-4o) để caption lại các slide có nhiều hình ảnh/sơ đồ phức tạp, biến hình ảnh thành text mô tả và gộp chung vào context của chunk đó.

---

## GIAI ĐOẠN 2: CHUNKING & EMBEDDING (BÍ QUYẾT RAG CHÍNH XÁC)
*Đây thường là nơi gây ra lỗi "RAG không khớp nội dung".*

### Skill 2.1: Semantic & Boundary-Aware Chunking
- **Vấn đề:** Cắt theo số lượng từ (ví dụ: 500 token/chunk) sẽ cắt ngang một ý tưởng đang nói dở.
- **Giải pháp:** 
  - Đối với PPTX, ranh giới tốt nhất chính là **Slide**. Hãy dùng `Slide-level chunking` (Mỗi slide là 1 chunk). 
  - Nếu slide quá dài, chia theo cấu trúc ngữ nghĩa (Semantic Splitting).

### Skill 2.2: Context Enrichment (Bơm thêm ngữ cảnh)
- **Kỹ thuật tối quan trọng:** Một chunk text lẻ tẻ như *"Đặc điểm thứ 3 là tính bền vững"* sẽ vô nghĩa nếu LLM hoặc Vector DB đọc độc lập.
- **Cách làm:** Bơm metadata vào **trực tiếp trong nội dung chunk trước khi embedding**.
  - *Thay vì embed:* `"Tính bền vững: Hệ thống duy trì hoạt động lâu dài."`
  - *Hãy embed:* `"Tên bài giảng: Kiến trúc Hệ thống | Chủ đề: Các đặc điểm của Microservices | Slide 14: Tính bền vững: Hệ thống duy trì hoạt động lâu dài."`
- **Tác dụng:** Vector sinh ra sẽ mang đậm ý nghĩa của ngữ cảnh lớn, giúp quá trình retrieve chính xác hơn hẳn.

---

## GIAI ĐOẠN 3: RETRIEVAL & RE-RANKING (TÌM KIẾM NÂNG CAO)

### Skill 3.1: Query Transformation (Biến đổi câu hỏi)
- **Vấn đề:** Người dùng hỏi trống không: *"Phần này có ưu điểm gì?"*. Hệ thống không biết "phần này" là gì.
- **Giải pháp:** Trước khi search DB, dùng LLM xử lý câu hỏi của người dùng cùng với lịch sử chat để tạo ra câu truy vấn hoàn chỉnh.
  - *User:* "Phần này có ưu điểm gì?"
  - *LLM Rewrite:* "Ưu điểm của kiến trúc Microservices được đề cập trong bài giảng là gì?"

### Skill 3.2: Hybrid Retrieval (Vector + Keyword)
- **Kỹ thuật:** Từ `claw-code`, chúng ta học được việc dùng `grep_search` kết hợp AI.
- **Áp dụng:** Dùng Vector Search (Dense) để tìm ý nghĩa tương đồng + BM25/Grep (Sparse) để tìm chính xác keyword đặc thù (mã môn học, thuật ngữ y khoa/IT). Trộn kết quả lại bằng thuật toán Reciprocal Rank Fusion (RRF).

### Skill 3.3: Re-ranking bằng Cross-Encoder hoặc LLM-as-a-Judge
- **Quy trình:**
  1. Lấy top 15 kết quả từ bước 3.2.
  2. Không đưa cả 15 kết quả vào LLM (gây nhiễu và tốn token).
  3. Dùng một model nhỏ (Cross-Encoder: `bge-reranker`) để chấm điểm lại sự liên quan giữa câu hỏi và 15 kết quả này.
  4. Lấy Top 3 - 5 kết quả tốt nhất để đưa vào prompt cuối cùng.

---

## GIAI ĐOẠN 4: INFERENCE & NOTEBOOKLM-LIKE UI
*Giao diện chat tương tác với tài liệu.*

### Skill 4.1: Source Citation (Trích dẫn nguồn)
- **Vấn đề:** Người dùng cần biết AI lấy thông tin từ đâu (Slide mấy? File nào?) giống như NotebookLM.
- **Giải pháp:** 
  - Bắt buộc LLM phải trả về định dạng có ID trích dẫn. Ví dụ prompt: `Bạn phải trích dẫn theo cú pháp [Slide X] vào cuối mỗi câu claim.`
  - Tại Frontend, map cái `[Slide X]` này thành một nút bấm để mở cửa sổ preview trực tiếp đến trang slide đó.

### Skill 4.2: Session & Memory Compression (Quản lý ngữ cảnh chat)
- **Vấn đề:** Chat dài sẽ làm quá tải Context Window.
- **Giải pháp (Từ `summary_compression.rs` của Claw Code):** 
  - Khi hội thoại vượt quá số lượng token nhất định, tự động gọi một task background chạy LLM để tóm tắt các turn cũ thành một đoạn ngắn gọn.
  - Chỉ giữ lại nguyên bản 3-5 lượt chat gần nhất.

---

## GIAI ĐOẠN 5: TỐI ƯU HÓA FRONTEND VÀ BACKEND (FIX JSON LOAD CHẬM)
*Giải quyết bài toán web lag khi tải tài liệu học tập.*

### Skill 5.1: Streaming JSON (NDJSON) và Phân trang (Pagination)
- **Vấn đề:** API ném nguyên một file JSON chứa 100 slide về Frontend. Browser đơ khi `JSON.parse()`.
- **Giải pháp:** 
  - **Backend:** Không gửi JSON mảng khổng lồ. Sử dụng NDJSON (Newline Delimited JSON) hoặc Server-Sent Events (SSE) (Giống cách `claw-code` stream event từ MCP).
  - **Frontend:** API trả về tới đâu, render tới đó.

### Skill 5.2: UI Virtualization (DOM Tối ưu)
- **Vấn đề:** Render cả 100 slide ra DOM cùng lúc (mỗi slide có text, hình, bình luận) làm trình duyệt sập.
- **Giải pháp:** Sử dụng kỹ thuật Virtualization (ví dụ: `react-window` hoặc `react-virtuoso`). Trình duyệt sẽ chỉ vẽ (render) 3-4 slide đang nằm trong khung hình của người dùng. Khi cuộn, các slide cũ bị xóa khỏi DOM, slide mới được thêm vào.

### Skill 5.3: MCP Bridge Architecture (Tách bạch Dữ liệu)
- Không gộp chung data của Document và data của Chat vào cùng một API response. 
- Xây dựng kiến trúc theo chuẩn Model Context Protocol (MCP): Frontend gọi Chat API độc lập, nếu LLM cần gọi tool lấy nội dung chi tiết của một slide, nó sẽ gọi MCP Server nội bộ để lấy riêng data đó trả về cho Frontend, giảm tải payload.

---

## CÁCH SỬ DỤNG FILE NÀY TRONG DỰ ÁN CỦA BẠN

Khi mang file này sang dự án RAG/NotebookLM của bạn, hãy cung cấp nó cho AI và ra các lệnh cụ thể dựa trên từng giai đoạn. 

**Ví dụ lệnh cụ thể:**
1. *"Hãy review lại file python xử lý PPTX của tôi và áp dụng **Skill 1.1** để trích xuất thêm cả Speaker Notes và phân loại Title/Body."*
2. *"Dựa trên **Skill 3.3**, hãy viết cho tôi một module Re-ranking bằng model BGE sau bước truy vấn ChromaDB."*
3. *"Hãy sửa lại component React render danh sách slide của tôi bằng cách áp dụng **Skill 5.2 Virtualization** để khắc phục lỗi lag."*
