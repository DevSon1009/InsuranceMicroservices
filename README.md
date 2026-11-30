# 🛡️ InsuranceMicroservices

Hệ thống quản lý bảo hiểm được xây dựng để thực hành kiến trúc microservices với **.NET 8** và **ASP.NET Core**. Dự án bao gồm các dịch vụ nghiệp vụ, API Gateway và giao diện Blazor WebAssembly.

## Mục lục

- [Chức năng](#chức-năng)
- [Kiến trúc và công nghệ](#kiến-trúc-và-công-nghệ)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Yêu cầu môi trường](#yêu-cầu-môi-trường)
- [Bắt đầu](#bắt-đầu)
- [Cấu hình dịch vụ](#cấu-hình-dịch-vụ)
- [Chạy ứng dụng](#chạy-ứng-dụng)
- [Kiểm thử](#kiểm-thử)
- [Tác giả](#tác-giả)

## Chức năng

| Thành phần | Vai trò |
|---|---|
| AuthService | Xác thực người dùng |
| PolicyService | Quản lý hợp đồng bảo hiểm |
| PolicySearchService | Tìm kiếm hợp đồng |
| ProductService | Quản lý sản phẩm bảo hiểm |
| PricingService | Tính phí bảo hiểm |
| PaymentService | Xử lý thanh toán |
| DocumentsService | Quản lý tài liệu |
| ChatService | Trò chuyện qua SignalR |
| DashboardService | Cung cấp dữ liệu cho dashboard |
| AgentPortalApiGateway | Định tuyến yêu cầu đến các dịch vụ |
| BlazorWasmClient | Giao diện người dùng |
| Eureka Server | Đăng ký và khám phá dịch vụ |

Đây là dự án thực hành; mức độ hoàn thiện và nguồn dữ liệu có thể khác nhau giữa các dịch vụ. Ví dụ, DashboardService sử dụng dữ liệu mẫu trong bộ nhớ. Xem [NOTES.md](NOTES.md) để biết thêm các ghi chú triển khai.

## Kiến trúc và công nghệ

- **Backend:** C#, .NET 8, ASP.NET Core và REST API.
- **Giao diện:** Blazor WebAssembly, Blazorise và SignalR.
- **Giao tiếp và xử lý:** Ocelot API Gateway, Eureka, MediatR, RabbitMQ.
- **Dữ liệu:** PostgreSQL, SQL Server hoặc cơ sở dữ liệu trong bộ nhớ tùy dịch vụ; Elasticsearch cho tìm kiếm hợp đồng.
- **Kiểm thử:** xUnit, ASP.NET Core testing và Testcontainers.

Không phải mọi dịch vụ đều sử dụng toàn bộ các công nghệ trên. Cấu hình và phụ thuộc thực tế được xác định riêng trong từng project.

## Cấu trúc dự án

```text
InsuranceMicroservices/
├── AgentPortalApiGateway/      # API Gateway
├── AuthService*/               # Xác thực
├── PolicyService*/             # Hợp đồng
├── PolicySearchService*/       # Tìm kiếm hợp đồng
├── PricingService*/            # Tính phí và kiểm thử tích hợp
├── ProductService*/            # Sản phẩm
├── PaymentService*/            # Thanh toán
├── DocumentsService*/          # Tài liệu
├── ChatService*/               # Trò chuyện
├── DashboardService*/          # Dashboard
├── BlazorWasmClient/           # Giao diện Blazor WebAssembly
├── Web/
├── eureka-server/              # Eureka Server
├── postgres/                   # Tài nguyên khởi tạo PostgreSQL
├── scripts/
├── InsuranceMicroservices.sln
├── NOTES.md
└── README.md
```

Các nhóm dịch vụ thường có project dịch vụ, project `*.Api` chứa các kiểu dùng chung và project `*.Test`. Project dịch vụ, không phải project `*.Api`, là project được dùng để chạy backend.

## Yêu cầu môi trường

- [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) và [Git](https://git-scm.com/downloads).
- [Visual Studio 2022](https://visualstudio.microsoft.com/) hoặc trình soạn thảo hỗ trợ .NET.
- PostgreSQL, SQL Server, RabbitMQ, Elasticsearch và Eureka tùy theo dịch vụ hoặc luồng nghiệp vụ cần chạy.
- Docker đang chạy để thực thi integration test của PricingService với Testcontainers.
- Java và Gradle Wrapper trong `eureka-server` nếu chạy Eureka Server từ mã nguồn.

Kiểm tra .NET SDK:

```powershell
dotnet --version
dotnet --list-sdks
```

## Bắt đầu

Ví dụ sử dụng PowerShell:

```powershell
git clone https://github.com/DevSon1009/InsuranceMicroservices.git
cd InsuranceMicroservices
dotnet restore InsuranceMicroservices.sln
dotnet build InsuranceMicroservices.sln
```

Bạn cũng có thể mở `InsuranceMicroservices.sln` bằng Visual Studio. `dotnet build` chỉ biên dịch; lệnh này không chạy kiểm thử.

## Cấu hình dịch vụ

1. Kiểm tra `appsettings.json`, `appsettings.Development.json` và `Properties/launchSettings.json` của từng dịch vụ trước khi chạy.
2. Với PostgreSQL, tham khảo [postgres/createdatabases.sql](postgres/createdatabases.sql) để tạo các cơ sở dữ liệu phục vụ bài thực hành. Script tạo cả người dùng và mật khẩu mẫu, vì vậy hãy xem và điều chỉnh trước khi chạy; không sử dụng thông tin mẫu trong môi trường thực tế.
3. Thiết lập connection string đúng theo dịch vụ:
   - PolicyService: `ConnectionStrings:DefaultConnection` cho PostgreSQL.
   - PaymentService: `ConnectionStrings:PgConnection` cho PostgreSQL.
   - ProductService: `ConnectionStrings:Products` cho SQL Server khi không dùng cơ sở dữ liệu trong bộ nhớ.
   - PolicySearchService: `ConnectionStrings:ElasticSearchConnection` cho Elasticsearch.
4. Kiểm tra cấu hình RabbitMQ, Eureka, các dịch vụ liên quan và địa chỉ gateway theo luồng cần sử dụng. PricingService hiện dùng kho dữ liệu trong bộ nhớ.

Sử dụng biến môi trường hoặc .NET User Secrets cho thông tin nhạy cảm; không đưa mật khẩu, khóa hoặc thông tin đăng nhập thực tế vào Git.

## Chạy ứng dụng

Khởi động các dịch vụ hạ tầng cần thiết và cấu hình các dịch vụ liên quan trước. Mở một terminal riêng cho mỗi project cần chạy. Ví dụ:

```powershell
# PricingService
dotnet run --project PricingService\PricingService.csproj

# API Gateway
dotnet run --project AgentPortalApiGateway\AgentPortalApiGateway.csproj

# Giao diện
dotnet run --project BlazorWasmClient\BlazorWasmClient.csproj
```

Chạy các dịch vụ backend khác tương tự, ví dụ:

```powershell
dotnet run --project PolicyService\PolicyService.csproj
```

Theo các launch profile mặc định, PricingService có Swagger tại `http://localhost:5040/swagger`, gateway tại `http://localhost:8099` và giao diện tại `http://localhost:5081`. Địa chỉ có thể thay đổi theo profile hoặc cấu hình môi trường. Việc chạy giao diện và gateway không tự khởi động các dịch vụ phía sau.

## Kiểm thử

Chạy một project kiểm thử:

```powershell
dotnet test PaymentService.Test\PaymentService.Test.csproj
dotnet test ProductService.Test\ProductService.Test.csproj
```

Chạy integration test của PricingService:

```powershell
dotnet test PricingService.IntegrationTest\PricingService.IntegrationTest.csproj
```

Integration test này khởi tạo PostgreSQL bằng Testcontainers và cần Docker đang chạy. Các bài kiểm thử khác có thể cần thêm dịch vụ hoặc cấu hình riêng.

Chạy các project kiểm thử trong solution:

```powershell
dotnet test InsuranceMicroservices.sln
```

Kiểm tra kết quả `Passed`, `Failed` và `Skipped` trong terminal. Nếu kiểm thử thất bại, xem thông báo lỗi cùng cấu hình các dịch vụ phụ thuộc.

## Tác giả

**Nguyễn Hoàng Sơn**

- GitHub: [DevSon1009](https://github.com/DevSon1009)
- Repository: [InsuranceMicroservices](https://github.com/DevSon1009/InsuranceMicroservices)

---

⭐ Nếu dự án hữu ích, hãy dành một Star để ủng hộ.
