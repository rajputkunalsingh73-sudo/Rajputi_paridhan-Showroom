from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create (or promote) a shopkeeper account that can use /dashboard/."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", default="")

    def handle(self, *args, **options):
        User = get_user_model()
        username = options["username"]
        password = getpass("Password: ")
        if password != getpass("Password (again): "):
            raise CommandError("Passwords did not match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages))
        user, created = User.objects.get_or_create(username=username, defaults={"email": options["email"]})
        user.set_password(password)
        user.is_staff = True
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Shopkeeper '{username}' {'created' if created else 'updated'}. Sign in at /dashboard/."))
