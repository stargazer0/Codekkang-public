-- MariaDB의 codekkang DB에서 SELECT 권한이 있는 운영자가 실행합니다.
-- 기본 기간은 실행 직전 24시간입니다. 변수는 현재 세션에서만 사용합니다.
SET @end_utc = UTC_TIMESTAMP(6);
SET @start_utc = @end_utc - INTERVAL 1 DAY;
-- 한국 시간으로 특정 날짜를 보려면 위 두 줄 대신 다음처럼 지정합니다.
-- SET @start_utc = '2026-12-13 00:00:00' - INTERVAL 9 HOUR;
-- SET @end_utc = @start_utc + INTERVAL 1 DAY;

-- 1. 후보 탈락 사유별 출제 요청 수. 검수 호출 자체의 실패는 중복 합산하지 않습니다.
SELECT reason, COUNT(DISTINCT request_id) AS failed_requests
FROM ai_failures
WHERE purpose = 'studio_generate'
  AND created_at >= @start_utc AND created_at < @end_utc
GROUP BY reason
ORDER BY failed_requests DESC, reason;

-- 2. 학과 서버 로그와 대조할 내역. 과제 ID와 제출 코드 해시는 제외합니다.
SELECT created_at + INTERVAL 9 HOUR AS failed_at_kst,
       purpose, request_id, reason, batch_id, slot, attempt, review_id, criteria
FROM ai_failures
WHERE purpose IN ('studio_generate', 'studio_review')
  AND created_at >= @start_utc AND created_at < @end_utc
ORDER BY created_at, id;
