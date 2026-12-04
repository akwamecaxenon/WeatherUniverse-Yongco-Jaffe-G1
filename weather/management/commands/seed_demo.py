from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from weather.models import SupportedLocation, UserLocation, WeatherAlertRule, WeatherReading


class Command(BaseCommand):
    help = 'Idempotently seed standard test accounts and sample weather data for deployment.'

    @transaction.atomic
    def handle(self, *args, **options):
        admin_user, created = User.objects.get_or_create(
            email='admin@weatheruniverse.test',
            defaults={
                'full_name': 'Weather Admin',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password('AdminTest123!')
            admin_user.save()

        member_user, created = User.objects.get_or_create(
            email='user@weatheruniverse.test',
            defaults={
                'full_name': 'Juan Dela Cruz',
                'role': User.Role.USER,
                'contact_number': '+63 917 555 0101',
            },
        )
        if created:
            member_user.set_password('UserTest123!')
            member_user.save()

        other_user, created = User.objects.get_or_create(
            email='other@weatheruniverse.test',
            defaults={
                'full_name': 'Maria Clara',
                'role': User.Role.USER,
                'contact_number': '+63 917 555 0202',
            },
        )
        if created:
            other_user.set_password('UserTest123!')
            other_user.save()

        location_specs = [
            ('Cebu City', 'Central Visayas', Decimal('10.31570'), Decimal('123.88540')),
            ('Mandaue City', 'Central Visayas', Decimal('10.32360'), Decimal('123.92230')),
            ('Lapu-Lapu City', 'Central Visayas', Decimal('10.31030'), Decimal('123.94940')),
            ('Talisay City', 'Central Visayas', Decimal('10.24470'), Decimal('123.84940')),
        ]
        locations = {}
        for name, region, lat, lon in location_specs:
            loc, _ = SupportedLocation.objects.get_or_create(
                name=name,
                defaults={'region': region, 'latitude': lat, 'longitude': lon, 'is_active': True},
            )
            locations[name] = loc

        reading_specs = [
            (
                'Cebu City',
                Decimal('33.5'),
                82,
                85,
                Decimal('42.0'),
                WeatherReading.Condition.THUNDERSTORM,
            ),
            (
                'Mandaue City',
                Decimal('31.0'),
                72,
                35,
                Decimal('18.5'),
                WeatherReading.Condition.CLOUDY,
            ),
            (
                'Lapu-Lapu City',
                Decimal('32.2'),
                68,
                15,
                Decimal('14.0'),
                WeatherReading.Condition.SUNNY,
            ),
        ]
        for loc_name, temp, hum, rain, wind, cond in reading_specs:
            loc = locations[loc_name]
            if not WeatherReading.objects.filter(location=loc).exists():
                WeatherReading.objects.create(
                    location=loc,
                    recorded_by=admin_user,
                    temperature_c=temp,
                    humidity_pct=hum,
                    rain_probability_pct=rain,
                    wind_speed_kmh=wind,
                    condition=cond,
                )

        ul_cebu, _ = UserLocation.objects.get_or_create(
            user=member_user,
            location=locations['Cebu City'],
            defaults={'nickname': 'Campus', 'is_default': True},
        )
        ul_mandaue, _ = UserLocation.objects.get_or_create(
            user=member_user,
            location=locations['Mandaue City'],
            defaults={'nickname': 'Home', 'is_default': False},
        )
        UserLocation.objects.get_or_create(
            user=other_user,
            location=locations['Lapu-Lapu City'],
            defaults={'nickname': 'Resort', 'is_default': True},
        )

        WeatherAlertRule.objects.get_or_create(
            user=member_user,
            user_location=ul_cebu,
            metric=WeatherAlertRule.Metric.RAIN,
            defaults={'threshold_value': Decimal('75.0'), 'is_active': True},
        )
        WeatherAlertRule.objects.get_or_create(
            user=member_user,
            user_location=ul_mandaue,
            metric=WeatherAlertRule.Metric.TEMP,
            defaults={'threshold_value': Decimal('35.0'), 'is_active': True},
        )

        self.stdout.write(self.style.SUCCESS('Seeded Weather Universe demo accounts and sample weather data.'))
