<?php
/**
 * 下载 luokexi_rochelle.vpk（24,076,500 字节）。
 * InfinityFree 静态文件单件上限 10MB，这里从 parts/ 顺序流式拼回完整文件。
 */
const PARTS = ['luokexi_rochelle.vpk.aa', 'luokexi_rochelle.vpk.ab', 'luokexi_rochelle.vpk.ac'];
const FILENAME = 'luokexi_rochelle.vpk';
const TOTAL_SIZE = 24076500;

$base = __DIR__ . '/';
$size = 0;
foreach (PARTS as $p) {
    if (!is_file($base . $p)) {
        http_response_code(500);
        exit("missing part: $p");
    }
    $size += filesize($base . $p);
}
if ($size !== TOTAL_SIZE) {
    http_response_code(500);
    exit("size mismatch: $size");
}

header('Content-Type: application/octet-stream');
header('Content-Disposition: attachment; filename="' . FILENAME . '"');
header('Content-Length: ' . $size);
header('X-Content-Type-Options: nosniff');
@set_time_limit(0);
while (ob_get_level() > 0) {
    ob_end_flush();
}
foreach (PARTS as $p) {
    $f = fopen($base . $p, 'rb');
    if (!$f) {
        http_response_code(500);
        exit("cannot open part: $p");
    }
    while (!feof($f)) {
        echo fread($f, 512 * 1024);
        flush();
    }
    fclose($f);
}
