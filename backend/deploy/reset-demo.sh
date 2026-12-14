#!/bin/sh
# Nightly: wipe the demo and load it fresh (cron 04:20).
docker exec jobs sh -c 'python manage.py flush --noinput && python manage.py load_catalog && python manage.py seed_demo'
