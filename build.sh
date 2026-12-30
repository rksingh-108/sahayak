#!/usr/bin/env bash
# Runs on the free host at every deploy.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
