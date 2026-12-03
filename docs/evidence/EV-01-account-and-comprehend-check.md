# EV-01: Kiểm tra tài khoản AWS, quyền Amazon Comprehend và Service Quotas

- **Mã bằng chứng:** EV-01
- **Mục liên quan:** Mục 9.2, Phụ lục E.2, Phụ lục F.1 & F.4 (Kiểm tra tài khoản Free Plan & quyền gọi Comprehend trước khi triển khai)
- **Ngày giờ thực hiện:** 02/12/2026 15:19 (UTC+7)
- **Người thực hiện:** Thành viên nhóm (AWS CloudShell)
- **Khu vực (Region):** `ap-southeast-2` (Asia Pacific - Sydney — region mặc định được AWS gán cố định cho dự án trên Free Plan qua `settings.aws.com`)
- **Tài khoản / Role:** Account `2334****6886` (che 4 số giữa khi công khai), role `arn:aws:sts::2334****6886:assumed-role/AccountFullAccessRole/...`

---

## 1. Thao tác & Lệnh đã chạy

1. `aws sts get-caller-identity`
2. `aws comprehend detect-sentiment --region ap-southeast-2 --language-code en --text "The product works well, fast shipping, totally worth the price."`
3. `aws comprehend detect-key-phrases --region ap-southeast-2 --language-code en --text "The product works well, fast shipping, totally worth the price."`
4. `aws service-quotas list-service-quotas --region ap-southeast-2 --service-code comprehend --query "Quotas[].[QuotaName, Value, Unit]" --output table`
5. Kiểm tra khả năng truy cập các dịch vụ khác trên `ap-southeast-2`:
   - `aws amplify list-apps --region ap-southeast-2`
   - `aws cognito-idp list-user-pools --max-results 5 --region ap-southeast-2`
   - `aws sqs list-queues --region ap-southeast-2`
   - `aws apigatewayv2 get-apis --region ap-southeast-2`
   - `aws dynamodb list-tables --region ap-southeast-2`
   - `aws s3 ls`
   - `aws lambda list-functions --region ap-southeast-2`
   - `aws cloudformation list-stacks --region ap-southeast-2`
   - `aws sns list-topics --region ap-southeast-2`
   - `aws logs describe-log-groups --region ap-southeast-2 --max-items 5`
   - `aws iam list-roles --max-items 5`

---

## 2. Kết quả ghi nhận

| Dịch vụ / Nội dung kiểm tra | Trạng thái | Chi tiết kết quả |
| :--- | :--- | :--- |
| **Amazon Comprehend (`DetectSentiment`)** | **BỊ CHẶN (`AccessDeniedException`)** | `explicit deny in a service control policy` (`p-fqfmn96r`) trên gói Free Plan hiện tại |
| **Amazon Comprehend (`DetectKeyPhrases`)** | **BỊ CHẶN (`AccessDeniedException`)** | `explicit deny in a service control policy` (`p-fqfmn96r`) trên gói Free Plan hiện tại |
| **Quota TPS mặc định của Comprehend (`ap-southeast-2`)** | **ĐÃ XÁC MINH** | `DetectSentiment`: **50.0 TPS**; `DetectKeyPhrases`: **25.0 TPS**; `BatchDetectKeyPhrases`: **25.0 TPS** |
| **AWS Amplify** | **DÙNG ĐƯỢC** | `{"apps": []}` |
| **Amazon Cognito** | **DÙNG ĐƯỢC** | `{"UserPools": []}` |
| **Amazon SQS** | **DÙNG ĐƯỢC** | Lệnh chạy thành công (chưa có queue) |
| **API Gateway v2 (HTTP API)** | **DÙNG ĐƯỢC** | `{"Items": []}` |
| **Amazon DynamoDB** | **DÙNG ĐƯỢC** | `{"TableNames": []}` |
| **Amazon S3** | **DÙNG ĐƯỢC** | Lệnh chạy thành công (chưa có bucket) |
| **AWS Lambda** | **DÙNG ĐƯỢC** | `{"Functions": []}` |
| **AWS CloudFormation** | **DÙNG ĐƯỢC** | `{"StackSummaries": []}` |
| **Amazon SNS** | **DÙNG ĐƯỢC** | `{"Topics": []}` |
| **Amazon CloudWatch Logs** | **DÙNG ĐƯỢC** | `{"logGroups": []}` |
| **AWS IAM** | **DÙNG ĐƯỢC** | Đọc danh sách role thành công (`AccountFullAccessRole`, service roles...) |

---

## 3. Log thô (đã che Account ID)

```text
~ $ aws comprehend detect-sentiment --region ap-southeast-2 --language-code en --text "The product works well, fast shipping, totally worth the price."
aws: [ERROR]: An error occurred (AccessDeniedException) when calling the DetectSentiment operation: User: arn:aws:sts::2334****6886:assumed-role/AccountFullAccessRole/3458d428-9021-7077-308b-9f452edb50e5 is not authorized to perform: comprehend:DetectSentiment with an explicit deny in a service control policy: arn:aws:organizations::****:policy/****/service_control_policy/p-fqfmn96r

~ $ aws comprehend detect-key-phrases --region ap-southeast-2 --language-code en --text "The product works well, fast shipping, totally worth the price."
aws: [ERROR]: An error occurred (AccessDeniedException) when calling the DetectKeyPhrases operation: User: arn:aws:sts::2334****6886:assumed-role/AccountFullAccessRole/3458d428-9021-7077-308b-9f452edb50e5 is not authorized to perform: comprehend:DetectKeyPhrases with an explicit deny in a service control policy: arn:aws:organizations::****:policy/****/service_control_policy/p-fqfmn96r
```

Bảng Quota TPS đáng chú ý từ `aws service-quotas list-service-quotas --service-code comprehend`:

- `DetectSentiment throttle limit in transactions per second`: `50.0`
- `DetectKeyPhrases throttle limit in transactions per second`: `25.0`
- `BatchDetectKeyPhrases throttle limit in transactions per second`: `25.0`
- `BatchDetectTargetedSentiment throttle limit in transactions per second`: `25.0`
- `DetectSyntax throttle limit in transactions per second`: `25.0`

---

## 4. Kết luận & Hành động tiếp theo

1. **Nguyên nhân chặn:** Gói **AWS Free Plan** (tài khoản mới theo cơ chế `settings.aws.com`) áp dụng Service Control Policy (SCP) giới hạn tập con dịch vụ và **chặn Amazon Comprehend** (`explicit deny`), trong khi toàn bộ 11 dịch vụ hạ tầng cốt lõi (`Amplify`, `Cognito`, `SQS`, `API Gateway`, `DynamoDB`, `S3`, `Lambda`, `CloudFormation`, `SNS`, `CloudWatch Logs`, `IAM`) đều truy cập được.
2. **Region cố định:** Gói hiện tại khóa region mặc định là `ap-southeast-2` (Sydney), thay vì `ap-southeast-1` (Singapore) trong thiết kế ban đầu.
3. **Hướng triển khai đã chốt:** Do giảng viên xác nhận Comprehend chỉ là dịch vụ gợi ý và cho phép dùng phương án thay thế không tốn phí, nhóm có thể giữ nguyên gói **Free Plan** tại `ap-southeast-2` và thay bước gọi Comprehend trong Lambda Layer `common` bằng bộ phân tích cảm xúc & trích xuất từ khóa miễn phí (ví dụ VADER/scikit-learn + YAKE chạy nội bộ trong Lambda, hoặc cân nhắc ECR/API ngoài tùy mức độ ưu tiên).
