SAN PHAM NOP - BAI THUC HANH 12

1. Bao-cao-kiem-chung.pdf
   Bao cao phan tich ket qua kiem thu va danh gia hieu suat kien truc.
2. Bao-cao-kiem-chung.html
   Ban HTML co bang ket qua, hai bieu do SVG va anh minh chung that tu Bai
   thuc hanh 11; dung lam nguon xuat PDF.
3. ket-qua-12-kich-ban.csv
   Du lieu tong hop 12 kich ban, mo duoc bang Excel/LibreOffice.
4. create-report.py
   Doc 12 summary JSON, tao CSV, HTML, PDF va cap nhat test-run-manifest.json.
   Chay tu thu muc performance: python create-report.py
   (can Microsoft Edge de xuat PDF).
5. performance-k6.js va run-performance.ps1
   Script k6 va lenh cau hinh/chay 12 kich ban.
6. payload-pricing.json va seed-policy.json
   Payload va du lieu kiem thu.
7. raw-results/
   12 summary JSON goc, 12 raw JSON va test-run-manifest.json.
8. *-backend-log.txt
   Log backend de doi chieu tai workspace; khong dua vao goi Task 2.
9. screenshots/
   Anh minh chung duoc chon: k6, Elasticsearch va ket qua tim kiem.

Bao cao su dung ket qua thuc hien Bai thuc hanh so 11. Anh minh chung da duoc
chen truc tiep vao PDF; so lieu trong bang va bieu do duoc tao tu 12 summary
JSON goc va co the doi chieu theo Test Run ID.

Luu y: Bao cao ghi ro summary k6 co mau thuan giua error rate 0% va threshold
rate<0.01=false trong ca 12 luot; can doi chieu hoac chay lai truoc khi ket
luan threshold da dat.
