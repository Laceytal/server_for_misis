#!/usr/bin/env bash
# Функциональные тесты: bash tests.sh http://127.0.0.1:8080 admin_login admin_password
B=${1:-http://127.0.0.1:8080}; AL=${2:-admin}; AP=${3:-}
c(){ printf "%-45s -> expected %s, got " "$1" "$2"; shift 2; }
t(){ name="$1"; exp="$2"; shift 2; got=$(curl -s -o /dev/null -w "%{http_code}" "$@"); echo "$name: expected $exp, got $got $([ "$got" = "$exp" ] && echo OK || echo FAIL)"; }
J='Content-Type: application/json'; U="u$RANDOM"
t "GET catalog" 200 $B/api/products
t "filter category" 200 "$B/api/products?category=party"
t "register" 201 -X POST $B/api/auth/register -H "$J" -d "{\"login\":\"$U\",\"password\":\"password123\"}"
t "register duplicate" 409 -X POST $B/api/auth/register -H "$J" -d "{\"login\":\"$U\",\"password\":\"password123\"}"
t "login wrong password" 401 -X POST $B/api/auth/login -H "$J" -d "{\"login\":\"$U\",\"password\":\"wrongwrong\"}"
UT=$(curl -s -X POST $B/api/auth/login -H "$J" -d "{\"login\":\"$U\",\"password\":\"password123\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
P='{"name":"Test","category":"party","min_players":2,"max_players":4,"minutes":20,"price":100}'
t "create product no auth" 401 -X POST $B/api/products -H "$J" -d "$P"
t "create product as user" 403 -X POST $B/api/products -H "$J" -H "Authorization: Bearer $UT" -d "$P"
t "favorite add" 200 -X PUT $B/api/favorites/1 -H "Authorization: Bearer $UT"
t "logout" 200 -X POST $B/api/auth/logout -H "Authorization: Bearer $UT"
t "reuse token after logout" 401 $B/api/favorites -H "Authorization: Bearer $UT"
if [ -n "$AP" ]; then
 AT=$(curl -s -X POST $B/api/auth/login -H "$J" -d "{\"login\":\"$AL\",\"password\":\"$AP\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
 t "create product as admin" 201 -X POST $B/api/products -H "$J" -H "Authorization: Bearer $AT" -d "$P"
fi
