<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Third Party Services
    |--------------------------------------------------------------------------
    |
    | This file is for storing the credentials for third party services such
    | as Resend, Postmark, AWS, and more. This file provides the de facto
    | location for this type of information, allowing packages to have
    | a conventional file to locate the various service credentials.
    |
    */

    // API FastAPI lewat jaringan compose (DESAIN-TEKNIS 2.2). Panel memanggil
    // /internal/* dengan header X-Internal-Token: Latih ulang, rekomendasi
    // untuk form Produksi, dan /internal/graphql untuk dashboard, prediksi,
    // dan laporan agar angkanya sama dengan aplikasi (UAT-14).
    'pos_api' => [
        'url' => env('API_INTERNAL_URL', 'http://api:8000'),
        'token' => env('INTERNAL_TOKEN', ''),
        'timeout' => (int) env('API_INTERNAL_TIMEOUT', 15),
    ],

    'postmark' => [
        'key' => env('POSTMARK_API_KEY'),
    ],

    'resend' => [
        'key' => env('RESEND_API_KEY'),
    ],

    'ses' => [
        'key' => env('AWS_ACCESS_KEY_ID'),
        'secret' => env('AWS_SECRET_ACCESS_KEY'),
        'region' => env('AWS_DEFAULT_REGION', 'us-east-1'),
    ],

    'slack' => [
        'notifications' => [
            'bot_user_oauth_token' => env('SLACK_BOT_USER_OAUTH_TOKEN'),
            'channel' => env('SLACK_BOT_USER_DEFAULT_CHANNEL'),
        ],
    ],

];
