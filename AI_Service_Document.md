# AI Service — Tài liệu Mô tả Kỹ thuật

---

## 1. Vai trò của AI Service trong hệ thống

AI Service đóng vai trò là lớp trí tuệ trung tâm của nền tảng e-commerce, chịu trách nhiệm phân tích hành vi người dùng và cung cấp các phản hồi thông minh theo thời gian thực. Service này không đơn thuần là một module gợi ý sản phẩm thông thường mà tích hợp đồng thời ba năng lực cốt lõi: học máy chuỗi thời gian thông qua sequence modeling, truy vấn đồ thị tri thức thông qua knowledge graph, và sinh ngôn ngữ tự nhiên có ngữ cảnh thông qua RAG-based generation.

Trong kiến trúc tổng thể, AI Service hoạt động như một service độc lập được Flask REST API phục vụ, nhận yêu cầu từ frontend và trả về kết quả dưới dạng JSON. Toàn bộ logic AI được đóng gói bên trong service này, giúp phần còn lại của hệ thống bao gồm giao diện người dùng, catalog sản phẩm và giỏ hàng không cần biết chi tiết bên trong.

---

## 2. Phạm vi nghiệp vụ

AI Service xử lý bốn nhóm nghiệp vụ chính trong hệ thống.

Nhóm thứ nhất là dự đoán hành vi người dùng. Dựa trên chuỗi hành động gần nhất của một người dùng bao gồm tám loại hành vi là view, click, add_to_cart, purchase, wishlist, review, share và remove_from_cart, hệ thống dự đoán hành động tiếp theo có khả năng xảy ra cao nhất. Thông tin này được dùng để điều chỉnh nội dung hiển thị chủ động trước khi người dùng ra quyết định.

Nhóm thứ hai là gợi ý sản phẩm cá nhân hoá. Khi người dùng tìm kiếm hoặc thêm sản phẩm vào giỏ, hệ thống truy vấn KB_Graph để tìm sản phẩm tương đồng dựa trên hành vi đồng xuất hiện của toàn bộ cộng đồng người dùng, tức là những sản phẩm thường được xem hoặc mua cùng nhau bởi nhiều người dùng khác nhau.

Nhóm thứ ba là xử lý hội thoại thông minh thông qua RAG Chat. Người dùng có thể đặt câu hỏi bằng ngôn ngữ tự nhiên. Hệ thống phân tích ý định của câu hỏi, truy xuất thông tin liên quan từ KB_Graph, sau đó tổng hợp câu trả lời có kèm danh sách sản phẩm phù hợp.

Nhóm thứ tư là quản lý ngữ cảnh phiên làm việc. Mỗi phiên người dùng được duy trì một lịch sử hành động tối đa hai mươi bước gần nhất để mô hình sequence có đủ ngữ cảnh khi thực hiện suy luận và dự đoán.

---

## 3. Kiến trúc tổng quan

Hệ thống được tổ chức theo ba tầng rõ ràng, mỗi tầng đảm nhận một vai trò riêng biệt và giao tiếp với nhau theo chiều dọc.

Tầng trên cùng là giao diện người dùng chạy trên trình duyệt, được xây dựng bằng HTML, CSS và JavaScript thuần. Tầng này gửi các yêu cầu HTTP dạng REST lên tầng giữa và nhận kết quả JSON để hiển thị cho người dùng.

Tầng giữa là ứng dụng Flask đóng vai trò trung gian điều phối. Tầng này tiếp nhận yêu cầu từ giao diện, gọi đến hai thành phần AI độc lập là mô hình học máy và RAG Chat Engine, tổng hợp kết quả rồi trả về cho tầng trên. Mô hình học máy là biLSTM đã được huấn luyện trước, nhận vào chuỗi hành vi gần đây và trả ra dự đoán hành vi tiếp theo. RAG Chat Engine là thành phần xử lý ngôn ngữ tự nhiên, chịu trách nhiệm phân tích ý định, truy vấn đồ thị và tạo phản hồi.

Tầng dưới cùng là Neo4j KB_Graph, nơi lưu trữ toàn bộ tri thức về mối quan hệ giữa người dùng, sản phẩm và danh mục. Đây là nguồn dữ liệu chính mà RAG Chat Engine truy vấn để lấy thông tin ngữ cảnh phục vụ cho gợi ý và hội thoại. Ngoài Neo4j, dữ liệu sản phẩm thô cũng được đọc từ file CSV phục vụ cho việc hiển thị catalog.

---

## 4. Định nghĩa API

Hệ thống cung cấp sáu endpoint chính phục vụ cho các nghiệp vụ khác nhau.

Endpoint tìm kiếm nhận yêu cầu POST tại đường dẫn /api/search với tham số là chuỗi từ khoá người dùng nhập vào. Hệ thống trả về ba nhóm thông tin gồm danh sách sản phẩm khớp từ khoá lấy từ catalog, danh sách sản phẩm gợi ý từ RAG và KB_Graph, một thông điệp ngôn ngữ tự nhiên giải thích kết quả, và dự đoán hành vi tiếp theo của người dùng từ mô hình biLSTM.

Endpoint thêm vào giỏ hàng nhận yêu cầu POST tại đường dẫn /api/add_to_cart với tham số là mã sản phẩm. Hệ thống ghi nhận hành động vào lịch sử phiên, cập nhật giỏ hàng, truy vấn KB_Graph để lấy sản phẩm tương đồng thông qua quan hệ SIMILAR_TO, đồng thời chạy dự đoán hành vi tiếp theo. Kết quả trả về gồm thông tin sản phẩm vừa thêm, số lượng sản phẩm trong giỏ, danh sách sản phẩm tương tự và dự đoán hành vi.

Endpoint chat nhận yêu cầu POST tại đường dẫn /api/chat với tham số là tin nhắn văn bản của người dùng. Đây là endpoint phức tạp nhất, kích hoạt toàn bộ pipeline RAG và trả về câu trả lời ngôn ngữ tự nhiên kèm danh sách sản phẩm liên quan và thông tin ý định được phân tích.

Endpoint gợi ý cá nhân nhận yêu cầu GET tại đường dẫn /api/recommendations. Hệ thống dựa vào mã người dùng trong phiên làm việc để truy vấn KB_Graph tìm sản phẩm mà người dùng này hay tương tác nhất, trả về danh sách gợi ý được cá nhân hoá.

Endpoint danh mục nhận yêu cầu GET tại đường dẫn /api/categories, trả về danh sách tám danh mục sản phẩm kèm số lượng sản phẩm và đánh giá trung bình của từng danh mục.

Hai endpoint quản lý giỏ hàng gồm GET /api/cart để lấy danh sách sản phẩm trong giỏ kèm tổng tiền, và POST /api/cart/remove để xoá một sản phẩm khỏi giỏ theo mã sản phẩm.

---

## 5. Luồng xử lý nghiệp vụ chi tiết

**Luồng tìm kiếm sản phẩm**

Khi người dùng nhập từ khoá và nhấn tìm kiếm, hệ thống trước tiên ghi nhận hành động click vào lịch sử phiên làm việc của người dùng đó. Tiếp theo, hệ thống thực hiện tìm kiếm full-text trực tiếp trên file products.csv, so khớp từ khoá với trường tên sản phẩm và tên danh mục để lấy danh sách kết quả ban đầu. Song song với bước đó, RAG Chat Engine được kích hoạt với câu truy vấn kết hợp từ khoá, engine phân tích ý định xác định đây là truy vấn tìm kiếm, sau đó gọi xuống Neo4j để tìm sản phẩm có tên hoặc danh mục chứa từ khoá đó. Kết quả từ Neo4j được đưa vào bộ sinh ngôn ngữ để tạo ra thông điệp phản hồi thân thiện. Đồng thời, mô hình biLSTM nhận vào chuỗi lịch sử hành vi hiện tại của người dùng đã được bổ sung thêm hành động click vừa ghi nhận, mã hoá chuỗi thành vector số nguyên, đệm về độ dài cố định là mười bước, rồi chạy suy luận để dự đoán hành vi tiếp theo. Toàn bộ kết quả được tổng hợp và trả về cho frontend hiển thị cùng lúc.

**Luồng thêm vào giỏ hàng**

Khi người dùng bấm thêm một sản phẩm vào giỏ, hệ thống ghi nhận hành động add_to_cart vào lịch sử phiên và kiểm tra xem sản phẩm đó đã có trong giỏ chưa để tránh trùng lặp. Sau đó hệ thống truy vấn Neo4j tìm tất cả sản phẩm có quan hệ SIMILAR_TO với sản phẩm vừa thêm, sắp xếp theo điểm đồng xuất hiện giảm dần và lấy tối đa sáu sản phẩm tương tự nhất. Điểm đồng xuất hiện này được tính trong bước xây dựng KB_Graph trước đó, dựa trên số lượng người dùng đã tương tác với cả hai sản phẩm trong cùng một phiên. Cuối cùng mô hình biLSTM chạy dự đoán trên lịch sử hành vi mới nhất để xác định bước tiếp theo người dùng có thể thực hiện. Kết quả trả về frontend bao gồm thông báo xác nhận, số lượng sản phẩm trong giỏ cập nhật, danh sách sản phẩm tương tự để hiển thị trong phần gợi ý của sidebar giỏ hàng.

**Luồng hội thoại RAG Chat**

Khi người dùng gửi một tin nhắn trong cửa sổ chat, luồng xử lý diễn ra qua bốn giai đoạn liên tiếp. Giai đoạn đầu là phân tích ý định, hệ thống duyệt qua tin nhắn để tìm tên danh mục được đề cập như Electronics, Clothing hay Sports, đồng thời tìm các từ khoá chỉ hành động như tìm, mua, cần, gợi ý, trending để xác định loại yêu cầu. Kết quả là một đối tượng ý định chứa loại yêu cầu, danh mục liên quan nếu có, và từ khoá tìm kiếm nếu có. Giai đoạn hai là truy xuất từ KB_Graph, tuỳ theo loại ý định mà hệ thống gọi phương thức truy vấn Neo4j phù hợp. Nếu là yêu cầu tìm kiếm thì tìm sản phẩm theo từ khoá, nếu là yêu cầu xem trending thì lấy sản phẩm có nhiều lượt purchase nhất, nếu là yêu cầu gợi ý cá nhân thì lấy sản phẩm người dùng hay tương tác nhất, nếu là yêu cầu theo danh mục thì lấy sản phẩm thuộc danh mục đó sắp xếp theo rating. Giai đoạn ba là sinh phản hồi, nếu hệ thống có Anthropic API key thì gọi Claude API với ngữ cảnh từ KB_Graph và danh sách sản phẩm để tạo câu trả lời tự nhiên, nếu không có thì dùng template phản hồi được định nghĩa sẵn theo từng loại ý định. Giai đoạn bốn là trả kết quả, toàn bộ câu trả lời và danh sách tối đa sáu sản phẩm được gửi về frontend, nơi JavaScript hiển thị trong bong bóng chat kèm card sản phẩm có thể click để thêm vào giỏ ngay trong cửa sổ chat.

**Luồng dự đoán hành vi**

Mỗi khi cần dự đoán hành vi tiếp theo, hệ thống lấy tối đa mười hành động gần nhất từ lịch sử phiên của người dùng. Nếu lịch sử có ít hơn mười hành động, phần đầu được đệm bằng giá trị không để đủ độ dài cố định. Mỗi hành động được mã hoá thành số nguyên tương ứng theo từ điển đã định nghĩa, ví dụ view là không, click là một, add_to_cart là hai, purchase là ba và tương tự cho các hành vi còn lại. Chuỗi số nguyên này được đưa vào mô hình biLSTM đã huấn luyện, mô hình xử lý chuỗi theo cả hai chiều xuôi và ngược để nắm bắt ngữ cảnh đầy đủ, sau đó đầu ra qua lớp Dense với hàm kích hoạt softmax cho ra xác suất của tám hành vi. Hành vi có xác suất cao nhất được chọn và trả về dưới dạng chuỗi tên hành vi.

---

## 6. Điểm mạnh của phiên bản hiện tại

Điểm mạnh đầu tiên là kiến trúc lai kết hợp hai nguồn tri thức bổ sung cho nhau. Mô hình biLSTM khai thác lịch sử cá nhân của từng người dùng để dự đoán hành vi, trong khi Neo4j KB_Graph khai thác hành vi tập thể của toàn bộ cộng đồng để tìm sản phẩm liên quan. Hai nguồn này không thay thế mà bổ sung, giúp kết quả gợi ý vừa cá nhân hoá vừa có tính cộng đồng.

Điểm mạnh thứ hai là khả năng hoạt động liên tục kể cả khi thiếu thành phần. Khi Neo4j không khả dụng, hệ thống tự động chuyển sang pandas fallback mà không gây lỗi cho người dùng. Khi không có Anthropic API key, hệ thống dùng template response thay vì dừng hoạt động. Thiết kế này đảm bảo tính sẵn sàng cao.

Điểm mạnh thứ ba là quy trình đánh giá mô hình nghiêm túc. Ba mô hình RNN, LSTM và biLSTM được huấn luyện và so sánh song song trên bốn metrics gồm Accuracy, F1-score, Precision và Recall. Việc chọn F1-score weighted làm tiêu chí chính phù hợp hơn Accuracy đơn thuần vì dữ liệu hành vi có sự mất cân bằng giữa các lớp, ví dụ hành vi view xuất hiện nhiều hơn hành vi review rất nhiều lần.

Điểm mạnh thứ tư là giao diện chat không theo khuôn mẫu chatbot thông thường. Thay vì hiển thị dạng hộp thoại văn bản đơn thuần như ChatGPT, cửa sổ chat được tích hợp trực tiếp vào trang mua sắm dưới dạng widget góc phải, hiển thị card sản phẩm tương tác được ngay bên trong cuộc hội thoại, tạo trải nghiệm mua sắm liền mạch.

---

## 7. Hạn chế và rủi ro kỹ thuật

Hạn chế đầu tiên là độ chính xác của mô hình còn ở mức vừa phải, đạt khoảng 34 phần trăm trên tập kiểm tra. Nguyên nhân chính là dữ liệu huấn luyện được sinh tổng hợp dựa trên ma trận xác suất Markov đơn giản, chưa phản ánh đủ sự phức tạp và đa dạng của hành vi người dùng thực tế. Với dữ liệu thực từ hệ thống vận hành, độ chính xác kỳ vọng sẽ cải thiện đáng kể.

Hạn chế thứ hai là không có cơ chế xác thực người dùng thực sự. Mã người dùng được gán ngẫu nhiên mỗi phiên và không liên kết với tài khoản cố định, dẫn đến lịch sử hành vi bị mất mỗi khi đóng trình duyệt. Điều này làm giảm tính cá nhân hoá theo thời gian dài.

Hạn chế thứ ba là mô hình không tự cập nhật. Mô hình biLSTM được huấn luyện một lần theo chế độ offline và cố định cho đến khi chạy lại quá trình huấn luyện thủ công. Không có cơ chế học tăng dần khi có dữ liệu hành vi mới, dẫn đến mô hình có thể lỗi thời theo thời gian.

Hạn chế thứ tư là phụ thuộc vào Neo4j chạy trên máy cục bộ. Cấu hình hiện tại kết nối đến localhost, không phù hợp cho môi trường triển khai trên server hoặc cloud mà không có chỉnh sửa thêm.

Hạn chế thứ năm là trạng thái giỏ hàng và lịch sử được lưu trong bộ nhớ thông qua Flask session, mất hoàn toàn khi server khởi động lại hoặc khi triển khai theo mô hình đa tiến trình.

---

## 8. Tiêu chí sẵn sàng tích hợp

Hệ thống được xem là sẵn sàng để tích hợp và trình bày khi đáp ứng đầy đủ tám tiêu chí sau.

Tiêu chí về dữ liệu yêu cầu file data_user500.csv tồn tại với ít nhất mười nghìn bản ghi hành vi và file products.csv tồn tại với ít nhất chín mươi sản phẩm trải đều trên tám danh mục. Hệ thống hiện đáp ứng với 13.847 bản ghi và 96 sản phẩm.

Tiêu chí về mô hình yêu cầu file models/model_best.h5 đã được tạo ra sau quá trình huấn luyện và so sánh ba mô hình, đồng thời ba file biểu đồ trong thư mục plots phải tồn tại để phục vụ báo cáo. Hệ thống hiện đáp ứng với mô hình biLSTM được lưu và ba biểu đồ so sánh đã được tạo.

Tiêu chí về cơ sở dữ liệu đồ thị yêu cầu Neo4j đang ở trạng thái RUNNING và script neo4j_graph.py đã được chạy thành công để nạp đầy đủ nodes và relationships vào KB_Graph.

Tiêu chí về hiệu năng yêu cầu endpoint tìm kiếm phản hồi trong vòng hai giây và endpoint chat phản hồi trong vòng ba giây trong điều kiện mạng cục bộ.

Tiêu chí về giao diện yêu cầu trang chủ hiển thị đúng danh sách sản phẩm, chức năng tìm kiếm hoạt động và trả về kết quả, chức năng thêm vào giỏ hoạt động và hiển thị gợi ý tương tự, và cửa sổ chat mở được với giao diện widget không phải kiểu ChatGPT.

---

## 9. Định hướng mở rộng

Hướng mở rộng đầu tiên là nâng cao chất lượng mô hình dự đoán. Cụ thể là tăng độ dài chuỗi đầu vào từ mười lên hai mươi đến ba mươi bước, bổ sung thêm các đặc trưng phong phú hơn vào input như mã sản phẩm, danh mục, giờ trong ngày và ngày trong tuần thay vì chỉ dùng loại hành vi đơn thuần. Về kiến trúc, có thể thử nghiệm mô hình dựa trên Transformer như BERT4Rec vốn đã được chứng minh đạt hiệu suất vượt trội trong bài toán gợi ý tuần tự.

Hướng thứ hai là tích hợp Collaborative Filtering để giải quyết bài toán cold-start, tức là người dùng mới chưa có đủ lịch sử hành vi. Kết hợp matrix factorization với mô hình sequence sẽ giúp hệ thống gợi ý tốt ngay cả với người dùng lần đầu truy cập.

Hướng thứ ba là xây dựng pipeline học trực tuyến để mô hình tự cập nhật định kỳ khi có thêm dữ liệu hành vi thực, sử dụng message queue như Kafka hoặc Redis stream để thu thập sự kiện người dùng liên tục mà không làm gián đoạn dịch vụ.

Hướng thứ tư là mở rộng KB_Graph với nhiều loại node và relationship hơn. Có thể thêm node Brand, Tag và Review cùng các quan hệ như HAS_TAG, WROTE_REVIEW và FREQUENTLY_BOUGHT_TOGETHER. Tích hợp thêm thuật toán nhúng đồ thị như node2vec hoặc GraphSAGE để tính toán độ tương đồng giữa sản phẩm dựa trên cấu trúc đồ thị thay vì chỉ đếm đồng xuất hiện.

Hướng thứ năm là tách AI Service thành microservice độc lập với container riêng, cổng riêng và cơ chế scale riêng biệt so với phần còn lại của hệ thống e-commerce. Điều này cho phép triển khai linh hoạt hơn và không ảnh hưởng đến các service khác khi cần nâng cấp hoặc bảo trì AI.

Hướng thứ sáu là tích hợp Claude API ở mức sâu hơn thông qua cơ chế tool use và function calling, cho phép Claude tự động sinh và thực thi câu truy vấn Cypher lên Neo4j dựa trên câu hỏi tự nhiên của người dùng, thay vì phải phân tích ý định thủ công bằng các quy tắc regex như hiện tại.
