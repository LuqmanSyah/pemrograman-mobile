<?php

namespace App\Services;

use RuntimeException;

/** API FastAPI tidak terjangkau atau membalas galat yang tidak terduga. */
class ApiTidakTersedia extends RuntimeException {}
