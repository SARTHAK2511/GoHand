#!/bin/bash
set -e
mkdir -p /app/site/bin /app/site/conf /app/site/logs
printf '#!/bin/sh\necho ready\n' > /app/site/bin/run.sh
printf 'port=8080\n' > /app/site/conf/app.conf
chmod 755 /app/site /app/site/bin; chmod 750 /app/site/bin/run.sh
chmod 700 /app/site/conf; chmod 640 /app/site/conf/app.conf; chmod 770 /app/site/logs
{
echo "total_requests=$(wc -l < /app/access.log | tr -d ' ')"
echo "errors_5xx=$(awk '{print $9}' /app/access.log | grep -c '^5')"
echo "unique_ips=$(awk '{print $1}' /app/access.log | sort -u | wc -l | tr -d ' ')"
echo "top_path=$(awk '{print $7}' /app/access.log | sort | uniq -c | sort -rn | head -1 | awk '{print $2}')"
} > /app/out.txt
