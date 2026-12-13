<?php

/*
 * Pesan validasi Bahasa Indonesia untuk aturan yang dipakai form panel.
 * Aturan lain jatuh ke pesan bawaan Laravel (bahasa Inggris); tambahkan di
 * sini bila dibutuhkan.
 */
return [
    'confirmed' => ':Attribute tidak cocok dengan konfirmasinya.',
    'email' => ':Attribute harus berupa alamat email yang valid.',
    'gt' => [
        'numeric' => ':Attribute harus lebih dari :value.',
    ],
    'integer' => ':Attribute harus berupa bilangan bulat.',
    'max' => [
        'file' => ':Attribute tidak boleh lebih dari :max kilobyte.',
        'numeric' => ':Attribute tidak boleh lebih dari :max.',
        'string' => ':Attribute tidak boleh lebih dari :max karakter.',
    ],
    'min' => [
        'numeric' => ':Attribute minimal :min.',
        'string' => ':Attribute minimal :min karakter.',
    ],
    'numeric' => ':Attribute harus berupa angka.',
    'password' => [
        'letters' => ':Attribute harus berisi minimal satu huruf.',
        'mixed' => ':Attribute harus berisi huruf besar dan huruf kecil.',
        'numbers' => ':Attribute harus berisi minimal satu angka.',
        'symbols' => ':Attribute harus berisi minimal satu simbol.',
        'uncompromised' => ':Attribute ini pernah bocor di internet. Pilih yang lain.',
    ],
    'required' => ':Attribute wajib diisi.',
    'same' => ':Attribute dan :other harus sama.',
    'unique' => ':Attribute sudah dipakai.',
];
