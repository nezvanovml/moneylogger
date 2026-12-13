$env:PYTHONPATH = 'C:\prog\github-nezvanovml\moneylogger\'
$env:SECRET_KEY = 'fGYvDTc3jbLgm3nMNeQg5JncbjRJVs'

python manage.py localserver
# docker compose -f docker-compose-local.yml up -d 