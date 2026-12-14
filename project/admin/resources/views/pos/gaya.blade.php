{{-- Gaya tambahan panel untuk tabel ringkas dan peta warna (M5). Panel tidak
     punya build Tailwind sendiri, jadi kelas kecil ini ditulis manual dan
     disisipkan lewat render hook HEAD_END (AdminPanelProvider). --}}
<style>
    .pos-tabel { width: 100%; border-collapse: collapse; font-size: .875rem; }
    .pos-tabel th { text-align: start; font-weight: 600; color: rgb(75 85 99); background: rgb(249 250 251); padding: .625rem .75rem; border-bottom: 1px solid rgb(229 231 235); white-space: nowrap; }
    .pos-tabel td { padding: .625rem .75rem; border-bottom: 1px solid rgb(243 244 246); vertical-align: top; }
    .pos-tabel tr:last-child td { border-bottom: 0; }
    .pos-tabel .kanan { text-align: end; font-variant-numeric: tabular-nums; }
    .pos-tabel .tebal td { font-weight: 600; }
    .pos-tabel tr.dipilih td { background: rgb(255 251 235); }
    .pos-tabel tr.bisa-dipilih { cursor: pointer; }
    .pos-tabel tr.bisa-dipilih:hover td { background: rgb(249 250 251); }
    .pos-bingkai { border: 1px solid rgb(229 231 235); border-radius: .75rem; overflow: auto; }
    .pos-redup { color: rgb(107 114 128); font-size: .8125rem; }
    .pos-label { display: inline-block; border: 1px solid rgb(209 213 219); border-radius: 999px; padding: .0625rem .5rem; font-size: .75rem; color: rgb(75 85 99); white-space: nowrap; }
    .pos-angka-besar { font-size: 1.875rem; font-weight: 700; line-height: 1.2; font-variant-numeric: tabular-nums; }
    .pos-kv { display: grid; grid-template-columns: auto 1fr; gap: .5rem 1rem; font-size: .875rem; }
    .pos-kv dt { color: rgb(107 114 128); }
    .pos-kv dd { text-align: end; font-weight: 600; }
    .pos-heatmap { border-collapse: separate; border-spacing: 4px; font-size: .75rem; }
    .pos-heatmap th { font-weight: 500; color: rgb(107 114 128); padding: 0 .25rem; }
    .pos-heatmap td.sel { width: 3.25rem; height: 2.25rem; border-radius: .375rem; text-align: center; font-variant-numeric: tabular-nums; }
    .pos-heatmap td.tutup { border: 1px solid rgb(229 231 235); border-radius: .375rem; text-align: center; color: rgb(156 163 175); }
    .dark .pos-tabel th { background: rgb(255 255 255 / .05); color: rgb(209 213 219); border-color: rgb(255 255 255 / .1); }
    .dark .pos-tabel td { border-color: rgb(255 255 255 / .05); }
    .dark .pos-tabel tr.dipilih td { background: rgb(245 158 11 / .12); }
    .dark .pos-bingkai { border-color: rgb(255 255 255 / .1); }
</style>
