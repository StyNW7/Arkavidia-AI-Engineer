**CASE BRIEF**

**PATH PROJECT AI ENGINEER**

**ACADEMYA ARKAVIDIA 11.0**

# **AI-POWERED AUDIENCE FIT**

## **TELKOM AI CONNECT**

Milestone 2

Jumat, 25 Desember 2026

# **BAB 1: LATAR BELAKANG**

## **1.1. Konteks Telkom AI Connect**

Telkom AI Connect menyelenggarakan berbagai kegiatan pengembangan talenta AI. Setiap *event* dapat memiliki format, topik, lokasi, dan target audience yang berbeda. Karena kuota undangan personal di Luma terbatas, penyelenggara perlu memilih calon undangan yang paling relevan dengan tujuan suatu *event* dan memahami alasan di balik urutannya.

## **1.2. Kelanjutan dari Milestone 1**

Pada Milestone 1, kelompok membangun model Audience Fit yang menerima karakteristik *event*, lalu menghasilkan skor dan urutan peserta historis. Dalam praktiknya, penyelenggara biasanya menulis sasaran kegiatan dengan bahasa sehari-hari, misalnya ingin menjangkau audience teknis untuk *workshop* di Bandung. Deskripsi tersebut perlu diterjemahkan ke kategori, fitur, dan batasan yang dapat digunakan oleh model.

Telkom AI Connect menyediakan korpus berisi panduan, taksonomi topik, profil program, dan dokumen contoh *event*. Gunakan *retrieval-augmented generation* (RAG) untuk menemukan rujukan yang relevan ketika menafsirkan deskripsi target dan menyusun penjelasan hasil. Model Audience Fit tetap menghasilkan skor kandidat berdasarkan data historis dan fitur yang digunakan dalam pemodelan.

## **1.3. Tujuan Milestone 2**

Bangun *prototype* yang menerima deskripsi target *event*, menemukan dokumen relevan, memetakan target ke input model Milestone 1, dan menampilkan *ranking* beserta alasan yang dapat diperiksa. Tunjukkan cara menelusuri rujukan untuk memahami *event*, faktor model untuk menjelaskan kandidat, serta perilaku sistem saat informasi tidak tersedia atau belum memadai.

# **BAB 2: USE CASE AI-POWERED AUDIENCE FIT**

## **2.1. Pengguna dan Keputusan yang Didukung**

Pengguna utama adalah penyelenggara *event* Telkom AI Connect. Mereka memasukkan target kegiatan, memeriksa konteks dan batasan yang diterapkan, lalu meninjau prioritas undangan. Sistem membantu penyelenggara menyiapkan pilihan yang dapat ditelusuri. Keputusan akhir untuk menghubungi calon undangan tetap berada pada tim Telkom AI Connect.

## **2.2. Alur dan Peran Komponen**

| Komponen | Fungsi dalam prototype | Keluaran yang Dapat Diperiksa |
| ----- | ----- | ----- |
| **Deskripsi target event** | Menerima kebutuhan penyelenggara dalam bahasa sehari-hari, termasuk lokasi, format, topik, atau kebutuhan audience jika disebutkan. | Masukan asli dan batasan yang dinyatakan pengguna. |
| **Retrieval** | Mengambil *chunk* referensi yang membantu menafsirkan format, topik, atau kebutuhan audience. | Dokumen, bagian atau halaman, serta *chunk* yang mendukung pemetaan. |
| **Pemetaan karakteristik** | Menerjemahkan deskripsi dan referensi ke nilai yang dikenali *pipeline* fitur dari Milestone 1\. | Karakteristik terstruktur, asal setiap nilai, dan atribut yang belum dapat ditentukan. |
| **Scoring dan ranking** | Menjalankan model Audience Fit dari Milestone 1 terhadap kandidat historis yang memenuhi cakupan. | Identitas sintetis, skor, peringkat, dan faktor model atau bukti historis yang tersedia. |
| **Generation** | Menyusun penjelasan berdasarkan bukti dokumen dan hasil model. | Alasan, referensi sumber yang relevan, dan pernyataan keterbatasan jika diperlukan. |

## **2.3. Contoh Penggunaan**

### **2.3.1. Deskripsi *Workshop* Teknis**

Penyelenggara ingin mengadakan *workshop* di Bandung untuk audience yang tertarik dengan praktik AI. Lokasi dapat diambil dari masukan yang eksplisit. Panduan tipe program dan taksonomi dapat membantu menafsirkan format atau kategori. Gunakan hasil pemetaan pada model yang sudah dilatih. Jika *pipeline* tidak memiliki fitur lokasi atau kategori tertentu, jelaskan bagaimana batasan tersebut diperlakukan dalam hasil.

### **2.3.2. Alasan Rekomendasi yang Dapat Ditinjau**

Dalam demo, contoh penjelasan dapat menyebut kandidat sintetis memiliki riwayat registrasi pada format yang sejenis apabila hal itu tercatat. Dokumen program mendukung penafsiran format atau topik *event*. Bukti riwayat dan faktor model mendukung alasan peringkat kandidat. Jika profesi atau keahlian tidak tercatat, nyatakan keterbatasannya. Persona sasaran dalam dokumen segmentasi menggambarkan kondisi yang ingin dijangkau sehingga penjelasan tentang individu tetap harus ditopang data kandidat.

# **BAB 3: DATA DAN KORPUS STUDI KASUS**

## **3.1. *Dataset* Registrasi Telkom AI Connect**

[**Participants of Telkom AI Connect Events (Synthesized)**](https://docs.google.com/spreadsheets/d/1HFTEigJItI8saZhH7bb0xKzsAsOSUyrLUcr0tJ5Oi88/edit?usp=sharing)

*Spreadsheet* sintetis dari Milestone 1 tetap menjadi rujukan data *event*, riwayat registrasi, dan identitas sintetis kandidat. Gunakan kontrak fitur, batas waktu pengamatan, serta *pipeline* *preprocessing* yang telah ditetapkan. Registrasi menunjukkan aktivitas yang tercatat. Informasi tentang profesi, jabatan, tingkat keahlian, atau kehadiran hanya dapat digunakan apabila tersedia dan didukung oleh sumber yang tepat.

## **3.2. Korpus Dokumen Pengetahuan Telkom AI Connect**

[**Folder Korpus Dokumen Pengetahuan Telkom AI Connect**](https://drive.google.com/drive/folders/1brbGGdDJ24-xffntsgKFWLs5-9e40wZC?usp=sharing)

Gunakan dokumen di folder sebagai sumber *retrieval* dan rujukan penjelasan. Folder berisi 10 PDF, termasuk dua versi company profile dan tiga Terms of Reference (ToR) *event*. Kelompok perlu memahami fungsi setiap jenis dokumen agar pencarian menghasilkan sumber yang tepat untuk kebutuhan masukan.

| Kelompok Dokumen | Peran dalam prototype |
| ----- | ----- |
| **Company profile dan FAQ Knowledge Base** | Memberi konteks tentang program, istilah, dan batasan kasus. Tinjau bagian yang berulang pada dua versi profil dan catat versi yang dipakai. |
| **Program Types Guideline dan Event Topic Taxonomy** | Membantu menentukan pilihan format program serta label topik yang konsisten dengan rujukan partner. |
| **Audience Targeting Guideline dan Audience Invitation Strategy Guideline** | Memberi konteks tentang kebutuhan audience, segmentasi, dan tujuan strategi undangan. Cocokkan informasi yang digunakan dengan konteks suatu *event*. |
| **ToR event** | Memberi contoh kegiatan yang telah direncanakan, termasuk format dan sasaran dalam konteks spesifik. Periksa kesesuaian contoh sebelum menggunakannya untuk *event* lain. |

## **3.3. Artefak yang Digunakan Kembali**

Siapkan model terlatih, langkah *preprocessing*, daftar fitur, aturan pembentukan kandidat, dan laporan evaluasi Milestone 1\. Gunakan aturan yang sama ketika membangun fungsi *scoring* *prototype*. Jika kelompok memperbaiki model atau mengubah kontrak fitur, dokumentasikan perubahan, alasannya, serta dampaknya terhadap hasil perbandingan.

## **3.4. Ketentuan Penggunaan Sumber**

Gunakan *dataset* dan korpus pada ruang dengan akses yang sesuai. Simpan API key melalui konfigurasi yang terlindungi. Pilih cuplikan sintetis atau agregat ketika memperlihatkan hasil demo. Sebutkan bahwa data peserta bersifat sintetis jika hasil pengerjaan dipakai dalam portofolio.

# **BAB 4: RANCANGAN PIPELINE DAN EVALUASI**

## **4.1. Menetapkan Kontrak Masukan dan Keluaran**

### **4.1.1. Input Pengguna dan Karakteristik *Event***

Daftarkan karakteristik *event* yang dapat diterima oleh model Milestone 1\. Untuk setiap karakteristik, tuliskan nama, tipe data, pilihan nilai jika ada, dan penanganan ketika nilainya tidak tersedia. Pisahkan masukan eksplisit dari hasil pemetaan berdasarkan dokumen. Jika format atau topik belum dapat disimpulkan, catat sebagai tidak diketahui atau minta penyelenggara memperjelas bagian yang diperlukan.

### **4.1.2. Keluaran untuk Penyelenggara**

Tampilkan ringkasan target yang dipahami sistem, daftar kandidat teratas, skor, urutan, alasan singkat, dan rujukan. Jelaskan arti skor serta jumlah kandidat yang ditampilkan. Gunakan nama sintetis atau kode kandidat. Catat jika ada atribut yang tidak dapat diverifikasi atau jika *retrieval* tidak menemukan sumber yang sesuai. Catat juga apabila peringkat hanya didukung sinyal historis terbatas.

## **4.2. Pemrosesan Korpus dan *Retrieval***

### **4.2.1. Ekstraksi, *Chunking*, dan Metadata**

Ekstrak teks PDF dan periksa apakah judul, penomoran halaman, serta struktur bagian tetap terbaca. Pisahkan dokumen menjadi *chunk* yang cukup untuk mempertahankan makna. Pada setiap *chunk*, simpan nama dokumen, nomor halaman atau judul bagian jika tersedia, serta identitas *chunk*. Catat perlakuan terhadap halaman tanpa teks, dokumen duplikat, dan pembaruan versi.

### **4.2.2. Embedding dan Index**

Buat embedding dari *chunk* yang dipakai dan simpan dalam index, misalnya menggunakan FAISS atau Chroma. Dokumentasikan model embedding, aturan *chunking*, dan pengaturan *retrieval* yang digunakan. Setelah pencarian, periksa beberapa hasil teratas untuk memastikan *chunk* yang ditemukan membahas kebutuhan yang diminta dan dapat ditelusuri ke PDF asal.

### **4.2.3. Memilih dan Memeriksa Referensi**

Tentukan jumlah *chunk* yang diteruskan kepada komponen pemetaan atau *generation*. Beri alasan pemilihan dan catat cara menilai relevansi. Untuk permintaan tentang format *workshop*, periksa apakah *chunk* menjelaskan format *workshop*. *chunk* yang hanya menyinggung AI atau kota sasaran belum tentu cukup untuk mendukung kategori yang dipilih.

## **4.3. Pemetaan Target dan Integrasi Model**

### **4.3.1. Dari Deskripsi ke Input Model**

Gunakan masukan penyelenggara dan *chunk* yang ditemukan untuk menghasilkan karakteristik terstruktur. Contohnya, masukan eksplisit *Workshop* di Bandung dapat menghasilkan format *workshop* dan lokasi Bandung apabila keduanya tersedia di skema model. Jika taksonomi memperkenalkan istilah yang belum ada di data pelatihan, petakan ke kategori yang memang didukung dan jelaskan rujukannya. Jika nilai kritis tetap belum tersedia, tampilkan permintaan klarifikasi sesuai ketentuan *prototype*.

### **4.3.2. Scoring dan Ranking**

Muat model serta *pipeline* *preprocessing* Milestone 1 dan bentuk fitur menggunakan aturan yang sama. Tetapkan populasi kandidat dan waktu pengamatan secara konsisten. Jalankan *scoring*, urutkan kandidat sesuai nilai model, dan pilih jumlah kandidat yang dapat ditinjau. Simpan hasil antara agar *reviewer* dapat memeriksa hubungan antara input terstruktur, data kandidat, skor, dan peringkat akhir.

## **4.4. *Generation*, Penjelasan, dan Keterbatasan**

### **4.4.1. Sumber Bukti dan Referensi**

Berikan kepada LLM konteks yang relevan dari korpus dan hasil model yang diperlukan untuk menyusun penjelasan. Tetapkan format jawaban supaya ringkasan target, *ranking*, faktor kandidat, dan referensi dapat dibaca terpisah. Cantumkan nama dokumen serta halaman atau bagian bila tersedia. Gunakan keluaran pemodelan untuk mendukung pernyataan mengenai riwayat calon undangan.

### **4.4.2. Perilaku pada Kondisi Tidak Pasti**

Tentukan respons sistem ketika input ambigu, referensi tidak memadai, atau atribut yang dibutuhkan belum tercatat. Sebagai contoh, sistem dapat meminta penyelenggara menentukan format atau topik lebih dahulu atau menyatakan bahwa data tidak menunjukkan profesi seseorang. Jika *retrieval* tidak menemukan rujukan yang relevan, jelaskan bagian yang belum dapat didukung. Pertahankan urutan dan skor model ketika *generation* menyusun teks penjelasan.

## **4.5. Evaluasi Kualitatif**

### **4.5.1. Skenario Pengujian**

Uji beberapa skenario dengan tujuan berbeda. Sertakan *input* pengguna, rujukan yang diharapkan atau relevan, rujukan yang benar-benar diperoleh, hasil pemetaan, contoh *ranking*, dan ringkasan kualitas jawaban. Sertakan bukti untuk kondisi dengan rujukan yang memadai dan kondisi ketika sistem perlu menyampaikan keterbatasan.

| Skenario | Pemeriksaan |
| ----- | ----- |
| **Workshop untuk audience teknis di Bandung** | Referensi membantu memetakan format serta topik. Hasil model dapat ditelusuri, dan penjelasan tidak menyimpulkan profesi kandidat dari satu pola registrasi. |
| **Kegiatan untuk pelaku usaha yang ingin memanfaatkan AI** | *Retrieval* menemukan rujukan yang relevan dengan tujuan bisnis. Pemetaan hanya memakai atribut yang didukung model. Bukti riwayat dijelaskan secara terbatas. |
| **Deskripsi kegiatan masih luas** | Sistem menyatakan asumsi atau meminta rincian penting. Rujukan yang diambil membantu menjelaskan informasi yang perlu diperjelas. |
| **Permintaan dengan bukti yang tidak tersedia** | Sistem menyatakan apa yang belum dapat didukung dan tidak mencantumkan rujukan yang tidak relevan. |

### **4.5.2. Kualitas *Retrieval*, *Ranking*, dan Penjelasan**

Nilai *retrieval* berdasarkan kecocokan *chunk* dengan kebutuhan pencarian. Tinjau pemetaan dan *ranking* secara terpisah dengan memeriksa input model serta kesesuaian urutan dengan keluaran Milestone 1\. Pada penjelasan, periksa kecocokan alasan dengan data historis, keterlacakan referensi, dan penanganan klaim yang tidak dapat didukung. Catat perbaikan dan tunjukkan bukti skenario yang dijalankan kembali apabila memungkinkan.

### **4.5.3. Contoh Pencatatan Temuan**

Simpan satu catatan evaluasi untuk setiap kali skenario dijalankan. Cantumkan masukan, versi index, nama dan bagian sumber, karakteristik hasil pemetaan, identitas model, jumlah kandidat, serta ringkasan *output*. Gunakan catatan tersebut untuk memeriksa apakah masalah terjadi saat pencarian, penafsiran, *scoring*, atau penyusunan penjelasan.

Contoh temuan *retrieval* adalah *chunk* FAQ lebih sering muncul untuk masukan tentang format *workshop* walaupun rujukan tipe program memberi penjelasan yang lebih relevan. Dokumentasikan *chunk* yang terambil, dampaknya pada pemetaan, dan perbaikan yang diuji. Contoh temuan *generation* adalah penjelasan menyatakan kandidat memiliki profesi tertentu ketika data hanya menunjukkan registrasi pada *event* teknis. Simpan keluaran contoh, sebutkan faktor yang benar-benar tersedia, serta periksa apakah perubahan *prompt* memperbaiki atribusi.

### **4.5.4. Pemeriksaan Konsistensi Model**

Bila hasil rekomendasi berubah setelah integrasi, jalankan kembali model dengan karakteristik *event* hasil pemetaan yang sama. Jika skor atau urutannya berbeda, periksa aturan kandidat, langkah *preprocessing*, dan bentuk input yang digunakan saat *scoring*. Jika urutannya sama, tetapi alasannya berubah, periksa konteks yang diberikan ke LLM dan kecocokan setiap alasan dengan bukti. Gunakan pemeriksaan ini untuk menilai integrasi tanpa menyamakan mutu narasi dengan kinerja model.

## **4.6. Batas Implementasi dan Reproduksibilitas**

*Prototype* dapat berupa *notebook* interaktif atau *endpoint* FastAPI sederhana. Antarmuka lengkap dan *deployment* ke lingkungan produksi berada di luar cakupan. Pilih LLM sesuai kebutuhan kelompok dan jelaskan keterbatasannya. Dokumentasikan dependensi, konfigurasi index, cara menyiapkan korpus, cara memuat model, *environment variable*, dan contoh *input* agar alur dapat dijalankan kembali tanpa mencantumkan nilai rahasia.

# **BAB 5: DELIVERABLES**

## **5.1. *Notebook* atau Script *Pipeline* RAG**

Sertakan berkas IPYNB atau PY yang memperlihatkan pemrosesan korpus, index *retrieval*, pemetaan karakteristik *event*, pemuatan model Milestone 1, *scoring*, dan *generation*. Beri keterangan pada tahap yang mengubah input serta tahap yang hanya menyusun penjelasan. Sertakan contoh *input*, struktur *output*, konfigurasi yang diperlukan, dan cara menjalankan *pipeline*.

## **5.2. Demo Prototype**

Cantumkan tautan rekaman video atau *prototype* yang dapat ditinjau pada slide demo. Tunjukkan satu alur dari deskripsi target hingga *ranking* dan penjelasan. Perlihatkan *chunk* yang mendukung pemetaan, *input* model, hasil pemeringkatan, serta perilaku ketika sumber relevan tidak tersedia. Gunakan kandidat sintetis pada cuplikan.

## **5.3. Laporan Evaluasi Kualitatif**

Sertakan skenario, referensi yang diperoleh, alasan penilaian relevansi, contoh *output*, kesalahan yang ditemukan, serta keterbatasan. Bedakan temuan pada *retrieval*, pemetaan, model, dan *generation*. Jika terjadi perubahan model Milestone 1, ringkas perubahan dan dampaknya agar perbandingan hasil dapat dipahami.

**5.4. Deck Dokumentasi**

Lanjutkan *deck* Milestone 1 pada berkas sumber yang sama. Pertahankan masalah, bukti, dan keputusan awal sebagai pembuka. Tambahkan bagian Milestone 2 berikut, lalu ekspor rangkaian keduanya sebagai satu PDF.

### **5.4.1. Problem Statement dan Tujuan Integrasi**

Tampilkan kembali masalah pemilihan calon undangan dan peran model Milestone 1\. Jelaskan kebutuhan baru saat penyelenggara memasukkan target dalam bahasa sehari-hari serta bagian yang dibantu oleh RAG.

### **5.4.2. Arsitektur Pipeline RAG**

Gambarkan urutan dari deskripsi target hingga hasil akhir. Tandai tahap pemrosesan korpus, *retrieval*, pemetaan karakteristik *event*, *scoring* oleh model Milestone 1, dan *generation* untuk penjelasan. Sebutkan artefak yang digunakan kembali.

### **5.4.3. Korpus, Chunking, dan Index**

Jelaskan sumber korpus, informasi yang disimpan sebagai metadata, cara memecah dokumen, dan cara membangun *index*. Tampilkan satu contoh *chunk* dengan judul atau bagian dokumen agar rujukan dapat diperiksa.

### **5.4.4. Retrieval dan Pemetaan Target**

Gunakan satu input contoh untuk menunjukkan *chunk* yang ditemukan dan alasan relevansinya. Perlihatkan bagaimana deskripsi target diubah menjadi karakteristik yang diterima model. Tandai bagian input yang jelas dan bagian yang masih memerlukan penafsiran.

### **5.4.5. Scoring, Ranking, dan Generation**

Tampilkan input model, skor, peringkat, dan contoh penjelasan rekomendasi. Hubungkan klaim pada penjelasan dengan data kandidat sintetis atau sumber yang diperoleh. Jelaskan perbedaan antara hasil yang dihitung model dan penjelasan yang disusun dari bukti tersebut.

**5.4.6. Demo Prototype**

Tampilkan satu alur yang dapat ditelusuri dari input sampai hasil rekomendasi. Sertakan cuplikan *prototype* atau rekaman beserta tautannya. Gunakan kandidat sintetis dan tunjukkan cara pengguna membaca peringkat serta rujukan.

### **5.4.7. Evaluasi Kualitatif**

Sajikan skenario uji, rujukan yang diperoleh, hasil pemetaan, dan contoh keluaran. Periksa relevansi *retrieval*, konsistensi peringkat dengan model, serta kecocokan alasan dengan bukti. Sebutkan kesalahan yang diamati dan perubahan yang sudah dilakukan.

### **5.4.8. Kondisi Bukti Terbatas**

Tunjukkan respons saat permintaan ambigu, informasi kandidat belum tercatat, atau dokumen yang relevan tidak ditemukan. Jelaskan apa yang dibatasi oleh kondisi tersebut dan bagaimana sistem menyampaikan keterbatasan atau meminta klarifikasi.

### **5.4.9. Lampiran dan Format Pengumpulan**

Tautkan *notebook* atau *script* RAG, demo *prototype*, dan laporan evaluasi kualitatif pada slide terkait. Ekspor rangkaian Milestone 1 dan Milestone 2 menjadi satu PDF untuk website Arkavidia. Uji tautan dari PDF hasil ekspor.

### **5.4.10. Catatan Penggunaan Konsep dan Referensi**

Peserta dapat menggunakan konsep, teori, metode, atau kerangka kerja di luar materi dan panduan. Jelaskan penerapannya dan cantumkan rujukan pada slide atau *deliverable* terkait. Pada daftar referensi di akhir *deck*, tuliskan penulis atau lembaga, judul, tahun jika tersedia, serta tautan atau DOI jika ada.

# **BAB 6: PENGUMPULAN DAN PEMERIKSAAN AKHIR**

## **6.1. Deliverables dan Lampiran dalam Deck**

Unggah satu PDF *deck* ke website Arkavidia. Sajikan hasil utama setiap *deliverable* di dalam *deck* dan sertakan tautan ke berkas atau ruang kerja lengkap pada slide terkait.

| Deliverables | Cara Penyertaan | Isi yang Diperiksa |
| ----- | ----- | ----- |
| **Notebook atau Script Pipeline RAG** | Tautan ke notebook IPYNB atau script PY | Alur lengkap, konfigurasi, integrasi model, dan contoh pemakaian. |
| **Demo prototype** | Tautan ke rekaman video atau *prototype* | Input, *retrieval*, pemetaan, skor, *ranking*, alasan, dan kondisi bukti terbatas. |
| **Laporan Evaluasi Kualitatif** | Tautan ke PDF atau DOCX laporan | Skenario, bukti *retrieval* dan jawaban, hasil pemeriksaan, serta keterbatasan. |
| **Deck Dokumentasi** | Satu PDF untuk diunggah ke website Arkavidia | Deck Milestone 1 yang dilanjutkan dengan rancangan RAG, contoh hasil, demo, dan evaluasi. |

## **6.2. Tata Cara dan *Deadline* Pengumpulan**

Satu perwakilan kelompok mengunggah satu PDF *deck* melalui halaman Milestone 2 Path Project di website Arkavidia. Gunakan format nama AI\_M2\_\[NamaKelompok\]\_Deck.pdf, misalnya AI\_M2\_Kelompok1\_Deck.pdf. Tenggat pengumpulan adalah Jumat, 25 Desember 2026, pukul 23.59 WIB. Sebelum mengunggah, buka PDF hasil ekspor.