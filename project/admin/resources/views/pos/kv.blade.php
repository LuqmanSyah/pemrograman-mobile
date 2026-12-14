{{-- Daftar label–nilai, mis. ringkasan model aktif. $baris: [label => nilai] --}}
<dl class="pos-kv">
    @foreach ($baris as $label => $nilai)
        <dt>{{ $label }}</dt>
        <dd>{{ $nilai }}</dd>
    @endforeach
</dl>
