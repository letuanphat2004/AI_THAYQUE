# RAG Chat Service — Tài liệu Mô tả Kỹ thuật

---

## 1. Mục tiêu

Dùng KB_Graph trong Neo4j làm nguồn tri thức chính cho bước truy hồi thông tin (Retrieval). Hệ thống truy vấn đồ thị để lấy ngữ cảnh thực tế về hành vi người dùng, mối quan hệ giữa các sản phẩm và xu hướng tiêu dùng của cộng đồng, thay vì chỉ dựa vào dữ liệu tĩnh.

Kết hợp với mô hình dự đoán hành vi biLSTM đã được chọn từ bước huấn luyện để tạo phản hồi tư vấn có ngữ cảnh. Mô hình biLSTM phân tích chuỗi hành vi gần nhất của người dùng và dự đoán hành động tiếp theo, giúp cá nhân hoá phản hồi theo từng người dùng cụ thể.

Trả về bằng chứng truy hồi để giải thích khuyến nghị theo hướng explainability. Mỗi phản hồi đi kèm thông tin nguồn gốc cho thấy sản phẩm được gợi ý dựa trên dữ liệu nào trong KB_Graph, giúp người dùng hiểu lý do đằng sau mỗi đề xuất.

---

## 2. Thành phần đã triển khai trong code

Service chính nằm trong file `rag_chat.py` và được tích hợp trực tiếp vào ứng dụng Flask tại `app.py`.

Endpoint chat chính là `POST /api/chat`, nhận tin nhắn văn bản từ người dùng và trả về phản hồi đầy đủ bao gồm câu trả lời, danh sách sản phẩm gợi ý và thông tin ý định được phân tích.

Endpoint tìm kiếm có gợi ý AI là `POST /api/search`, kết hợp tìm kiếm full-text với truy vấn KB_Graph để trả về kết quả phong phú hơn so với tìm kiếm thông thường.

Endpoint gợi ý cá nhân là `GET /api/recommendations`, truy vấn KB_Graph dựa trên lịch sử tương tác của người dùng trong phiên hiện tại để trả về danh sách sản phẩm phù hợp nhất.

Endpoint thêm giỏ hàng là `POST /api/add_to_cart`, ngoài việc cập nhật giỏ còn kích hoạt truy vấn quan hệ SIMILAR_TO trong KB_Graph để gợi ý sản phẩm liên quan ngay lập tức.

---

## 3. Cấu hình Neo4j

Cập nhật file `.env` với thông tin kết nối Neo4j đang chạy trên máy cục bộ thông qua Neo4j Desktop:

```
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=<your-password>
```

Các biến môi trường này được đọc tự động trong `config.py` thông qua thư viện python-dotenv. Khi không có file `.env`, hệ thống dùng giá trị mặc định đã khai báo trong `config.py`. Nếu Neo4j không khả dụng, hệ thống tự động chuyển sang chế độ pandas fallback để đảm bảo dịch vụ không bị gián đoạn.

---

## 4. Chuẩn bị dữ liệu graph

Sau khi có file `data/data_user500.csv` và `data/products.csv`, chạy script xây dựng KB_Graph để nạp toàn bộ dữ liệu vào Neo4j:

```
venv\Scripts\python.exe neo4j_graph.py
```

Kết quả mong đợi sau khi chạy thành công là hệ thống tạo ra đầy đủ các thành phần trong đồ thị. Về nodes, có 500 node User đại diện cho người dùng, 96 node Product đại diện cho sản phẩm, và 8 node Category đại diện cho danh mục. Về relationships, có hơn 13.000 quan hệ PERFORMED lưu chi tiết từng hành vi người dùng với thuộc tính action và timestamp, hơn 1.200 quan hệ PURCHASED chỉ lưu các lần mua hàng thành công, khoảng 800 quan hệ SIMILAR_TO giữa các cặp sản phẩm có điểm đồng xuất hiện từ 2 trở lên, và quan hệ BELONGS_TO nối mỗi sản phẩm với danh mục tương ứng.

---

## 5. Pipeline RAG đã áp dụng

Pipeline xử lý một yêu cầu chat diễn ra theo năm bước tuần tự.

Bước một là tiếp nhận câu hỏi và thông tin phiên. Hệ thống nhận tin nhắn văn bản từ người dùng cùng với mã người dùng của phiên hiện tại. Mã người dùng này được dùng để cá nhân hoá kết quả truy hồi từ KB_Graph theo lịch sử tương tác cá nhân.

Bước hai là phân tích ý định. Thành phần `_parse_intent()` trong `rag_chat.py` quét tin nhắn để xác định loại yêu cầu. Hệ thống nhận diện bốn loại ý định chính gồm search khi người dùng muốn tìm sản phẩm cụ thể, trending khi người dùng hỏi về sản phẩm phổ biến, recommend khi người dùng muốn gợi ý cá nhân, và category khi người dùng hỏi về một danh mục nhất định. Kết quả phân tích bao gồm loại ý định, danh mục liên quan nếu có, và từ khoá tìm kiếm nếu có.

Bước ba là truy hồi từ KB_Graph. Tuỳ theo ý định được phân tích, thành phần `_retrieve()` gọi phương thức truy vấn Neo4j tương ứng. Đối với ý định search, hệ thống chạy truy vấn tìm sản phẩm có tên hoặc danh mục chứa từ khoá. Đối với ý định trending, hệ thống truy vấn sản phẩm có nhiều quan hệ PERFORMED với action là purchase nhất. Đối với ý định recommend, hệ thống tìm sản phẩm người dùng đó đã tương tác nhiều nhất thông qua quan hệ PERFORMED. Đối với ý định category, hệ thống lấy sản phẩm thuộc danh mục tương ứng sắp xếp theo rating giảm dần.

Bước bốn là dự đoán hành vi bổ sung. Mô hình biLSTM nhận chuỗi lịch sử hành vi của người dùng trong phiên, mã hoá thành chuỗi số nguyên, đệm về độ dài mười bước và chạy suy luận để dự đoán hành vi tiếp theo. Kết quả dự đoán được đính kèm trong response để frontend có thể điều chỉnh giao diện phù hợp, ví dụ nếu dự đoán là purchase thì nổi bật nút thanh toán.

Bước năm là tổng hợp và sinh phản hồi. Thành phần `LLMGenerator` nhận ngữ cảnh từ KB_Graph và danh sách sản phẩm vừa truy hồi, sau đó tạo câu trả lời. Nếu hệ thống có Anthropic API key thì gọi Claude API để tạo câu trả lời tự nhiên và phong phú. Nếu không có API key thì dùng template response được định nghĩa sẵn theo từng loại ý định. Toàn bộ câu trả lời, danh sách sản phẩm và thông tin ý định được đóng gói thành response JSON trả về cho frontend.

---

## 6. Cấu trúc response chat

`POST /api/chat` trả về JSON với cấu trúc như sau.

Trường `reply` chứa câu trả lời cuối cùng dành cho người dùng dưới dạng văn bản tự nhiên, được tạo bởi Claude API hoặc template response tuỳ vào cấu hình.

Trường `products` chứa danh sách tối đa sáu sản phẩm được đề xuất, mỗi sản phẩm bao gồm đầy đủ thông tin gồm mã sản phẩm, tên, danh mục, giá, rating và đường dẫn ảnh.

Trường `intent` chứa bằng chứng truy hồi từ bước phân tích ý định, bao gồm loại ý định được nhận diện, danh mục liên quan nếu có, và từ khoá được dùng để truy vấn KB_Graph. Đây là thành phần explainability giúp hệ thống giải thích tại sao những sản phẩm đó được gợi ý.

Ví dụ một response điển hình khi người dùng hỏi về laptop trả về reply là câu tư vấn về các sản phẩm Electronics phù hợp, products là danh sách gồm Laptop Pro, Smart Watch và các sản phẩm Electronics có rating cao, và intent gồm type là search, category là Electronics, keyword là laptop.

---

## 7. Cơ chế Fallback

Hệ thống có hai tầng fallback đảm bảo hoạt động liên tục trong mọi điều kiện.

Tầng fallback thứ nhất là pandas fallback khi Neo4j không khả dụng. Lớp `PandasRetriever` trong `rag_chat.py` thực hiện các truy vấn tương đương trực tiếp trên DataFrame từ file CSV. Phương thức `get_user_favorites()` đếm tần suất xuất hiện sản phẩm trong lịch sử người dùng, `get_similar_products()` lấy sản phẩm cùng danh mục thay vì dùng quan hệ SIMILAR_TO, và `get_trending_products()` lấy sản phẩm có nhiều lượt purchase nhất từ toàn bộ dữ liệu hành vi.

Tầng fallback thứ hai là template response khi không có LLM API key. Bộ template được định nghĩa theo từng loại ý định, đảm bảo người dùng luôn nhận được phản hồi có nghĩa thay vì thông báo lỗi.

---

## 8. Điểm khác biệt so với RAG truyền thống

RAG truyền thống thường dùng vector database để tìm kiếm tương đồng ngữ nghĩa dựa trên embedding của văn bản. Hệ thống này thay thế vector search bằng graph traversal trên Neo4j, cho phép khai thác mối quan hệ có cấu trúc giữa người dùng và sản phẩm thay vì chỉ tìm kiếm theo nội dung văn bản.

Ưu điểm của cách tiếp cận này là ngữ cảnh truy hồi có tính giải thích cao hơn vì mỗi kết quả đều có thể truy nguyên về quan hệ cụ thể trong đồ thị, ví dụ sản phẩm A được gợi ý vì người dùng U0001 đã xem nó bảy lần hoặc vì hai mươi người dùng khác đã mua cả A và B trong cùng một phiên.

---

## 9. Định hướng nâng cấp

Hướng nâng cấp đầu tiên là tích hợp vector embedding bổ sung cho graph retrieval. Dùng sentence-transformers để tạo embedding cho mô tả sản phẩm, lưu vào Neo4j làm thuộc tính node, sau đó kết hợp tìm kiếm ngữ nghĩa với graph traversal để tăng độ phủ kết quả.

Hướng thứ hai là bổ sung quan hệ INTERACTION_SUMMARY tổng hợp từ dữ liệu PERFORMED, lưu thống kê views, clicks, carts và tổng tương tác cho từng cặp User-Product. Điều này giúp truy vấn gợi ý nhanh hơn và biểu đạt cường độ quan tâm thay vì chỉ đếm số lần xuất hiện.

Hướng thứ ba là tích hợp Claude API với cơ chế tool use để Claude tự động sinh câu truy vấn Cypher dựa trên câu hỏi tự nhiên, thay vì phân tích ý định thủ công bằng regex như hiện tại.
