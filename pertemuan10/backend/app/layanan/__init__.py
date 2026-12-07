"""Logika bisnis yang dipakai bersama oleh REST (`app/routers`) dan GraphQL (`app/gql`).

Modul di sini tidak mengenal HTTP: kesalahan dilempar sebagai exception dari
`galat.py`, lalu masing-masing lapisan menerjemahkannya (REST menjadi status
404/400, GraphQL menjadi item di `errors`).
"""
