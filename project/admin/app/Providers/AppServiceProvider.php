<?php

namespace App\Providers;

use App\Services\DataDashboard;
use Illuminate\Support\ServiceProvider;

class AppServiceProvider extends ServiceProvider
{
    /**
     * Register any application services.
     */
    public function register(): void
    {
        // Satu hasil query dashboard per request untuk semua widget (UAT-14).
        $this->app->scoped(DataDashboard::class);
    }

    /**
     * Bootstrap any application services.
     */
    public function boot(): void
    {
        //
    }
}
