import os
import sqlite3
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = 'Write and verify a new consistent SQLite snapshot outside the web root.'

    def add_arguments(self, parser):
        parser.add_argument('destination', type=Path)

    def handle(self, destination, **options):
        if connection.vendor != 'sqlite':
            raise CommandError('Use the database provider backup tool.')
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.close(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        out = sqlite3.connect(destination)
        try:
            connection.ensure_connection()
            connection.connection.backup(out)
            if out.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                raise CommandError('Snapshot failed integrity check')
            self.stdout.write('Snapshot integrity verified.')
        finally:
            out.close()

