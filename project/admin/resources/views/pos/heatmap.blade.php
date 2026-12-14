{{-- Peta warna rata-rata unit per jam (US-27 KP 3, wireframe W15). --}}
@if ($jam === [])
    <p class="pos-redup">Tidak ada penjualan pada rentang ini.</p>
@else
    <div style="overflow-x:auto">
        <table class="pos-heatmap">
            <thead>
                <tr>
                    <th></th>
                    @foreach ($jam as $j)
                        <th>{{ sprintf('%02d', $j) }}</th>
                    @endforeach
                </tr>
            </thead>
            <tbody>
                @foreach ($baris as $b)
                    <tr>
                        <th style="text-align:start; {{ $b['tutup'] ? 'color: rgb(156 163 175)' : 'color: inherit; font-weight:600' }}">{{ $b['nama'] }}</th>
                        @if ($b['tutup'])
                            <td class="tutup" colspan="{{ count($jam) }}">Tutup</td>
                        @else
                            @foreach ($b['sel'] as $i => $s)
                                <td class="sel" style="background: {{ $s['warna'] }}; color: {{ $s['gelap'] ? '#fff' : 'rgb(68 64 60)' }}"
                                    title="{{ $b['nama'] }} {{ sprintf('%02d.00', $jam[$i]) }}: rata-rata {{ number_format($s['nilai'], 1, ',', '.') }} unit">
                                    {{ $s['nilai'] > 0 ? number_format($s['nilai'], 1, ',', '.') : '' }}
                                </td>
                            @endforeach
                        @endif
                    </tr>
                @endforeach
            </tbody>
        </table>
    </div>
    <div style="display:flex; align-items:center; gap:.375rem; margin-top:.75rem" class="pos-redup">
        Sedikit
        @foreach ($warna as $w)
            <span style="display:inline-block; width:1.25rem; height:.875rem; border-radius:.25rem; background: {{ $w }}; border: 1px solid rgb(231 229 228)"></span>
        @endforeach
        Banyak
    </div>
@endif
