# Laporan Evaluasi Kualitatif — AI-Powered Audience Fit Milestone 2

Eksekusi `AudienceFit_M2_20261223_135634` · index `idx-81af1821d366` · model XGBoost M1 (SHA 491c10a95110e757) ·
generation llm · data peserta sintetis.

## 1. Ringkasan
- Model M1 dibangun ulang identik dengan laporan M1: True (Frekuensi 50, XGBoost 45 temuan uji @20).
- Retrieval per facet + hibrida + uji dukungan: Precision@3 0.94 (kueri mentah 0.31).
- Putar ulang 6 acara uji dari deskripsi: format benar 6/6, topik benar 6/6,
  temuan @20 37, atau 45 bila judul asli ditulis (input persis M1 45, Frekuensi 50).

## 2. Skenario
| skenario | status | rujukan_diharapkan | rujukan_diperoleh | pemetaan | ranking_contoh | rujukan_diharapkan_ditemukan | semua_rujukan_mendukung | urutan_model_dipertahankan | klaim_profesi |
|---|---|---|---|---|---|---|---|---|---|
| S1 Workshop untuk audience teknis di Bandung | ready_with_assumptions | format→program_types, audience→targeting, location→faq | D01-012 (strategy), D02-025 (targeting), D02-028 (targeting), D04-034 (taxonomy), D04-048 (taxonomy), D05-061 (faq), D06-078 (tor), D07-087 (tor), D08-097 (program_types), D08-099 (program_types) | format=Workshop [eksplisit] · topik=4.1 AI-Assisted Coding [asumsi] · segmen=Developer / Technical · lokasi=Bandung · tanggal=2027-02-20 [eksplisit] · kuota=20 | G0025 (0.303), G0200 (0.254), G0010 (0.254) | True | True | True | 0 |
| S2 Kegiatan untuk pelaku usaha yang ingin memanfaatkan AI | ready_with_assumptions | audience→targeting, format→program_types, topic→taxonomy | D01-012 (strategy), D02-028 (targeting), D02-029 (targeting), D04-035 (taxonomy), D04-048 (taxonomy), D04-049 (taxonomy), D06-078 (tor), D08-098 (program_types) | format=AI Clinic / Business Consultation [asumsi] · topik=5.4 AI for Growth & Decision Support [asumsi] · segmen=Business Owner · lokasi=- · tanggal=2027-02-18 [asumsi] · kuota=20 | G0200 (0.288), G0010 (0.254), G0025 (0.253) | True | True | True | 0 |
| S3 Deskripsi kegiatan masih luas | needs_clarification | clarify_format→program_types, clarify_topic→taxonomy | D04-033 (taxonomy), D04-039 (taxonomy), D04-052 (taxonomy), D08-097 (program_types), D08-098 (program_types), D08-099 (program_types) | format=- [tidak_diketahui] · topik=- [tidak_diketahui] · segmen=- · lokasi=- · tanggal=2027-01-19 [asumsi] · kuota=20 | G0006 (14.000), G0008 (14.000), G0004 (13.000) [sementara] | True | True | True | 0 |
| S4 Permintaan dengan bukti yang tidak tersedia | needs_clarification | limitation→faq, location→faq | D01-012 (strategy), D01-015 (strategy), D02-031 (targeting), D04-033 (taxonomy), D04-039 (taxonomy), D04-052 (taxonomy), D05-060 (faq), D05-061 (faq), D05-065 (faq), D08-097 (program_types), D08-098 (program_types), D08-099 (program_types) | format=- [tidak_diketahui] · topik=- [tidak_diketahui] · segmen=- · lokasi=Surabaya · tanggal=2027-02-18 [asumsi] · kuota=20 | G0006 (14.000), G0008 (14.000), G0004 (13.000) [sementara] | True | True | True | 0 |
| S5 Istilah dokumen di luar label data latih | ready_with_assumptions | format→program_types, audience→targeting, topic→taxonomy | D01-012 (strategy), D02-024 (targeting), D02-028 (targeting), D04-035 (taxonomy), D04-041 (taxonomy), D04-042 (taxonomy), D08-097 (program_types) | format=Webinar / Digital Talks [pemetaan_dokumen] · topik=5.1 AI for Workplace Productivity [pemetaan_dokumen] · segmen=Creator · lokasi=- · tanggal=2027-03-15 [asumsi] · kuota=30 | G0200 (0.254), G0025 (0.253), G0008 (0.217) | True | True | True | 0 |
| S6 Format yang tidak dikenal model | needs_clarification | topic→taxonomy, audience→targeting, clarify_format→program_types | D01-012 (strategy), D02-024 (targeting), D02-029 (targeting), D04-034 (taxonomy), D05-061 (faq), D08-097 (program_types), D08-098 (program_types), D08-099 (program_types) | format=tidak didukung [tidak_diketahui] · topik=4.3 AI Agents & Automation [pemetaan_dokumen] · segmen=Student · lokasi=Jakarta · tanggal=2027-04-10 [eksplisit] · kuota=20 | G0006 (14.000), G0008 (14.000), G0004 (13.000) [sementara] | True | True | True | 0 |

## 3. Retrieval (12 kueri berlabel)
| system | hit3 | mrr | prec3 | support3 |
|---|---|---|---|---|
| A: kueri mentah, dense | 0.5 | 0.368 | 0.306 | 0.333 |
| B: kueri facet, dense | 1.0 | 1.0 | 0.806 | 0.639 |
| C: kueri facet, hibrida + routing | 1.0 | 1.0 | 0.833 | 0.611 |
| E: B + uji dukungan | 1.0 | 1.0 | 0.875 | 1.0 |
| D: C + uji dukungan (pipeline) | 1.0 | 1.0 | 0.944 | 1.0 |

## 4. Pemetaan dan ranking pada acara uji
| event | format_benar | format_peta | format_cocok | topik_benar | topik_peta | topik_cocok | judul_kerja | tanggal_cocok | hits_m1_terstruktur | hits_dari_deskripsi | hits_deskripsi_berjudul | hits_frekuensi | pendaftar_dalam_cakupan |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Q3E01 | workshop | workshop | True | 5.3 (+5.4, 8.4) | 8.4 | True | AI Implementation & Adoption | True | 9 | 2 | 9 | 11 | 38 |
| Q3E02 | webinar | webinar | True | 8.1 (+5.2, 5.3) | 8.1 | True | AI Opportunity Discovery | True | 9 | 9 | 9 | 10 | 40 |
| Q3E03 | panel | panel | True | 8.2 (+5.2, 8.3) | 8.2 | True | AI Product Ideation | True | 8 | 9 | 8 | 8 | 42 |
| Q3E04 | workshop | workshop | True | 4.1 (+4.4, 8.3) | 4.1 | True | AI-Assisted Coding | True | 7 | 5 | 7 | 7 | 38 |
| Q3E05 | clinic | clinic | True | 5.4 (+5.2, 8.4) | 5.4 | True | AI for Growth & Decision Support | True | 7 | 7 | 7 | 8 | 33 |
| Q3E06 | clinic | clinic | True | 5.4 (+5.2, 8.4) | 5.4 | True | AI for Growth & Decision Support | True | 5 | 5 | 5 | 6 | 35 |

## 5. Perilaku pada kondisi tidak pasti
| kondisi | skenario | status | respons sistem | akibat pada hasil |
|---|---|---|---|---|
| Input ambigu / luas | S3 | needs_clarification | Format belum disebut. Pilih: Workshop, Webinar / Digital Talks, AI Clinic / Business Consultation, Panel Discussion / Talkshow, Learning Session. / Topik utama belum jelas. Sebutkan tema acara (mis. AI coding, konten kreator, AI untuk bisnis, etika AI). | Ranking Frekuensi sementara; asumsi tanggal & judul ditampilkan |
| Format tidak didukung model | S6 | needs_clarification | 'Hackathon' tidak ada di label data latih maupun Program Types | Format tidak dipaksakan; topik & segmen tetap dipetakan |
| Atribut tidak tercatat (profesi, keahlian, kehadiran) | S4 | needs_clarification | profesi/jabatan individu, tingkat keahlian, kehadiran (hanya registrasi yang tercatat) | Dinyatakan tidak dapat diterapkan dengan rujukan FAQ/Strategy |
| Retrieval tidak menemukan rujukan relevan | S4 | needs_clarification | istilah ['blockchain', 'kolektor', 'seni', 'kurator']: 0 dari 6 chunk teratas lolos | Tidak ada rujukan yang dikutip untuk topik tersebut |
| Lokasi diminta tetapi bukan fitur | S1/S4 | - | domisili tercatat dipakai sebagai penanda | Urutan model tidak berubah; kebijakan flag/filter dicatat |

## 6. Konsistensi model
| pemeriksaan | lulus | keterangan |
|---|---|---|
| Karakteristik sama dijalankan dua kali | True | urutan & skor identik |
| Pipeline dimuat ulang dari artefak Drive | True | SHA paket 491c10a95110e757 |
| Input persis M1 = putar ulang uji M1 (6 acara) | True | diuji dengan assert pada §12.2 (atol 1e-12) |
| Laporan uji M1 terulang (50 / 45 temuan) | True | [{'method': 'Frekuensi', 'hits': 50}, {'method': 'XGBoost', 'hits': 45}] |
| Generation tidak mengubah urutan (semua skenario) | True | dibandingkan dengan ranking model |
| Dua generation LLM pada input sama | True | urutan sama; 0 alasan berbeda kata-katanya |

## 7. Temuan per tahap
| tahap | temuan | dampak | perbaikan yang diuji | bukti setelah perbaikan |
|---|---|---|---|---|
| Retrieval | Kueri mentah 'workshop di Bandung…' menarik chunk ToR yang menyebut Bandung/AI Coding; definisi format di Program Types tidak masuk 3 besar. | Precision@3 kueri mentah 0.31 | Dekomposisi per facet + routing jenis dokumen + uji dukungan | Precision@3 0.94, lolos uji 100 % |
| Retrieval | Kueri batasan gabungan (profesi/keahlian/kehadiran) melewatkan FAQ 'registration vs attendance'. | G12 tanpa rujukan kehadiran | Kueri & uji dukungan khusus per atribut (LIMIT_QUERIES) | G12 menemukan FAQ #12 |
| Retrieval | Skor cosine e5 terkompresi: kueri blockchain tetap ~0,80. | Ambang skor tidak dapat membedakan | Uji dukungan literal + deteksi istilah di luar kosakata korpus | S4: 0 rujukan dikutip untuk blockchain/NFT |
| Pemetaan | Kemiripan embedding ke 35 child topic tidak tegas (selisih top-1 vs top-2 ≈ 0,002–0,01). | Topik salah/acak bila dipaksakan | Leksikon dua bahasa → Taxonomy; rantai segmen → contoh event; embedding hanya z ≥ 3,5 | Topik benar 6/6 pada putar ulang |
| Pemetaan | Format tidak disebut untuk pelaku usaha (S2). | Model butuh format | Asumsi berbasis Targeting Guideline (3/3 contoh = clinic) + pertanyaan konfirmasi | Status ready_with_assumptions |
| Pemetaan | Format di luar data latih (hackathon) atau istilah dokumen (seminar). | Risiko kategori dipaksakan | Istilah dokumen → kategori yang didukung dengan rujukan; format asing → klarifikasi | S5 webinar [pemetaan_dokumen]; S6 klarifikasi |
| Model | XGBoost M1 dan aturan Frekuensi berbeda tajam pada S2 (irisan 20 besar 7/20). | Penyelenggara bisa salah membaca skor sebagai kepastian | Kontrak M1 dipertahankan; peringkat operasional & faktor TreeSHAP ditampilkan | Tidak ada perubahan model |
| Model | Judul kerja dari taksonomi menggantikan judul asli. | Temuan @20 37 vs 45 (input persis) | Judul eksplisit dalam tanda kutip diutamakan; nama seri di dalam judul tidak lagi menimpa format | Temuan @20 45 bila judul asli ditulis (sama dengan input persis) |
| Generation | Keluaran bermasalah menyebut profesi, angka fiktif, dan urutan tertukar (uji fixture). | 7 temuan guardrail | Prompt beraturan + validasi urutan/rujukan/klaim/angka | Alasan diganti template berbasis fakta |
| Generation | gpt-oss-20b di prototype menulis jumlah seluruh event sebagai 'event dengan format sama' (10 dari 10 alasan DEMO). | Angka benar, label salah; lolos guardrail lama | Angka dikirim bersama labelnya; guardrail memeriksa pasangan angka dan label | Kasus yang sama kini ditolak (§10b dan tests/test_guardrail.py) |
| Generation | Arah faktor terbalik, faktor karangan, dan nama field JSON muncul di kalimat. | Penjelasan menyesatkan atau sulit dibaca | Pemeriksaan arah dan daftar faktor; perapian ejaan | Alasan LLM diterima pada S1–S6: 60/60 |

## 8. Keterbatasan
- Label M1 = registrasi; profesi, keahlian, dan kehadiran tidak tercatat. Segmen target bukan atribut kandidat.
- Lokasi bukan fitur M1; domisili tercatat hanya penanda/filter cakupan.
- Pemetaan topik bergantung leksikon dan contoh event pada Targeting Guideline; istilah di luar leksikon menjadi klarifikasi.
- Kueri berlabel retrieval disusun tim (12 kueri); perlu diperluas dengan masukan penyelenggara.
- Generation LLM dapat berubah kata-katanya antar-eksekusi; urutan & skor dijaga guardrail.
