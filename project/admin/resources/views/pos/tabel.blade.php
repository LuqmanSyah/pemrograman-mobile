{{--
    Tabel ringkas untuk data dari API (bukan model Eloquent).
    $kolom: list ['label' => ..., 'kanan' => bool]
    $baris: list ['sel' => list<string|Htmlable>, 'tebal' => bool, 'dipilih' => bool, 'klik' => ?string]
    $kosong: teks bila tidak ada baris.
--}}
<div class="pos-bingkai">
    <table class="pos-tabel">
        <thead>
            <tr>
                @foreach ($kolom as $k)
                    <th @class(['kanan' => $k['kanan'] ?? false])>{{ $k['label'] }}</th>
                @endforeach
            </tr>
        </thead>
        <tbody>
            @forelse ($baris as $b)
                <tr @class(['tebal' => $b['tebal'] ?? false, 'dipilih' => $b['dipilih'] ?? false, 'bisa-dipilih' => filled($b['klik'] ?? null)])
                    @if (filled($b['klik'] ?? null)) wire:click="{{ $b['klik'] }}" @endif>
                    @foreach ($b['sel'] as $i => $sel)
                        <td @class(['kanan' => $kolom[$i]['kanan'] ?? false])>{{ $sel }}</td>
                    @endforeach
                </tr>
            @empty
                <tr><td colspan="{{ count($kolom) }}" class="pos-redup">{{ $kosong ?? 'Tidak ada data.' }}</td></tr>
            @endforelse
        </tbody>
    </table>
</div>
