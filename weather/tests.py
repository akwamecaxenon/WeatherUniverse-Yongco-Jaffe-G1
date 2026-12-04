from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.template.loader import render_to_string
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import SupportedLocation, UserLocation, WeatherAlertRule, WeatherReading

User = get_user_model()
PASSWORD = 'Str0ng-Pass!word'


def make_user(email='user@example.com', role=User.Role.USER, **extra):
    extra.setdefault('full_name', 'Test User')
    return User.objects.create_user(email=email, password=PASSWORD, role=role, **extra)


class MonitoredLocationTests(TestCase):
    def setUp(self):
        self.user = make_user('alice@example.com', full_name='Alice Santos')
        self.cebu = SupportedLocation.objects.create(
            name='Cebu City', region='Central Visayas', latitude=Decimal('10.31570'), longitude=Decimal('123.88540')
        )
        self.mandaue = SupportedLocation.objects.create(
            name='Mandaue City', region='Central Visayas', latitude=Decimal('10.32360'), longitude=Decimal('123.92230')
        )
        self.client.force_login(self.user)

    def test_add_monitored_location_valid(self):
        response = self.client.post(
            reverse('weather:add_user_location'),
            {'location': self.cebu.pk, 'nickname': '  Home  ', 'is_default': True},
            follow=True,
        )
        self.assertRedirects(response, reverse('weather:my_locations'))
        self.assertContains(response, 'Cebu City added to your monitored locations.')
        saved = UserLocation.objects.get(user=self.user, location=self.cebu)
        self.assertEqual(saved.nickname, 'Home')
        self.assertTrue(saved.is_default)

    def test_add_duplicate_monitored_location_rejected(self):
        UserLocation.objects.create(user=self.user, location=self.cebu, nickname='Home')
        response = self.client.post(
            reverse('weather:add_user_location'),
            {'location': self.cebu.pk, 'nickname': 'Duplicate', 'is_default': False},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'You are already monitoring this location.')
        self.assertEqual(UserLocation.objects.filter(user=self.user, location=self.cebu).count(), 1)

    def test_setting_new_default_location_unsets_previous_default(self):
        first = UserLocation.objects.create(user=self.user, location=self.cebu, is_default=True)
        second = UserLocation.objects.create(user=self.user, location=self.mandaue, is_default=True)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)

    def test_deleting_default_location_promotes_next_location(self):
        first = UserLocation.objects.create(user=self.user, location=self.cebu, is_default=True)
        second = UserLocation.objects.create(user=self.user, location=self.mandaue, is_default=False)
        response = self.client.post(reverse('weather:delete_user_location', args=[first.pk]), follow=True)
        self.assertRedirects(response, reverse('weather:my_locations'))
        self.assertFalse(UserLocation.objects.filter(pk=first.pk).exists())
        second.refresh_from_db()
        self.assertTrue(second.is_default)

    def test_delete_location_requires_post(self):
        ul = UserLocation.objects.create(user=self.user, location=self.cebu)
        response = self.client.get(reverse('weather:delete_user_location', args=[ul.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(UserLocation.objects.filter(pk=ul.pk).exists())

    def test_invalid_location_id_returns_404(self):
        self.assertEqual(self.client.get(reverse('weather:edit_user_location', args=[99999])).status_code, 404)
        self.assertEqual(self.client.post(reverse('weather:delete_user_location', args=[99999])).status_code, 404)


class WeatherAlertRuleTests(TestCase):
    def setUp(self):
        self.user = make_user('bob@example.com', full_name='Bob Cruz')
        self.admin = make_user('admin@example.com', role=User.Role.ADMIN, full_name='Admin User')
        self.cebu = SupportedLocation.objects.create(name='Cebu City', region='Central Visayas')
        self.user_loc = UserLocation.objects.create(user=self.user, location=self.cebu, nickname='Campus')
        self.client.force_login(self.user)

    def test_create_alert_rule_valid_and_triggers_banner(self):
        WeatherReading.objects.create(
            location=self.cebu,
            recorded_by=self.admin,
            temperature_c=Decimal('36.5'),
            humidity_pct=80,
            rain_probability_pct=90,
            wind_speed_kmh=Decimal('45.0'),
            condition=WeatherReading.Condition.THUNDERSTORM,
        )
        response = self.client.post(
            reverse('weather:add_alert_rule'),
            {
                'user_location': self.user_loc.pk,
                'metric': WeatherAlertRule.Metric.RAIN,
                'threshold_value': '80.0',
                'is_active': True,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse('weather:my_alerts'))
        self.assertContains(response, 'Weather alert rule created.')
        self.assertContains(response, 'Active Triggered Alerts (1)')
        self.assertEqual(WeatherAlertRule.objects.filter(user=self.user).count(), 1)

    def test_create_alert_rule_invalid_threshold_rejected(self):
        response = self.client.post(
            reverse('weather:add_alert_rule'),
            {
                'user_location': self.user_loc.pk,
                'metric': WeatherAlertRule.Metric.RAIN,
                'threshold_value': '150.0',
                'is_active': True,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('threshold_value', response.context['form'].errors)
        self.assertContains(response, 'between 0% and 100%')
        self.assertEqual(WeatherAlertRule.objects.count(), 0)

    def test_duplicate_alert_rule_for_same_location_and_metric_rejected(self):
        WeatherAlertRule.objects.create(
            user=self.user,
            user_location=self.user_loc,
            metric=WeatherAlertRule.Metric.TEMP,
            threshold_value=Decimal('35.0'),
        )
        response = self.client.post(
            reverse('weather:add_alert_rule'),
            {
                'user_location': self.user_loc.pk,
                'metric': WeatherAlertRule.Metric.TEMP,
                'threshold_value': '38.0',
                'is_active': True,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already have an alert rule for this location and metric')
        self.assertEqual(WeatherAlertRule.objects.filter(user=self.user).count(), 1)

    def test_edit_and_delete_alert_rule_valid(self):
        rule = WeatherAlertRule.objects.create(
            user=self.user,
            user_location=self.user_loc,
            metric=WeatherAlertRule.Metric.WIND,
            threshold_value=Decimal('50.0'),
        )
        edit_res = self.client.post(
            reverse('weather:edit_alert_rule', args=[rule.pk]),
            {
                'user_location': self.user_loc.pk,
                'metric': WeatherAlertRule.Metric.WIND,
                'threshold_value': '75.0',
                'is_active': False,
            },
            follow=True,
        )
        self.assertRedirects(edit_res, reverse('weather:my_alerts'))
        rule.refresh_from_db()
        self.assertEqual(rule.threshold_value, Decimal('75.0'))
        self.assertFalse(rule.is_active)

        del_res = self.client.post(reverse('weather:delete_alert_rule', args=[rule.pk]), follow=True)
        self.assertRedirects(del_res, reverse('weather:my_alerts'))
        self.assertFalse(WeatherAlertRule.objects.filter(pk=rule.pk).exists())

    def test_delete_alert_rule_requires_post(self):
        rule = WeatherAlertRule.objects.create(
            user=self.user,
            user_location=self.user_loc,
            metric=WeatherAlertRule.Metric.TEMP,
            threshold_value=Decimal('34.0'),
        )
        self.assertEqual(self.client.get(reverse('weather:delete_alert_rule', args=[rule.pk])).status_code, 405)
        self.assertTrue(WeatherAlertRule.objects.filter(pk=rule.pk).exists())


class AdminWeatherManagementTests(TestCase):
    def setUp(self):
        self.admin = make_user('admin@example.com', role=User.Role.ADMIN, full_name='Admin User')
        self.cebu = SupportedLocation.objects.create(name='Cebu City', region='Central Visayas')
        self.client.force_login(self.admin)

    def test_admin_add_supported_location_valid(self):
        response = self.client.post(
            reverse('weather:manage_locations'),
            {
                'name': '  Lapu-Lapu City  ',
                'region': 'Central Visayas',
                'latitude': '10.31030',
                'longitude': '123.94940',
                'is_active': True,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse('weather:manage_locations'))
        self.assertContains(response, 'Supported location &quot;Lapu-Lapu City&quot; added.')
        self.assertTrue(SupportedLocation.objects.filter(name='Lapu-Lapu City').exists())

    def test_admin_add_supported_location_invalid_coordinates_rejected(self):
        # Out-of-range latitude
        res_range = self.client.post(
            reverse('weather:manage_locations'),
            {'name': 'Invalid Lat', 'region': 'Region VII', 'latitude': '95.00000', 'longitude': '123.00000', 'is_active': True},
        )
        self.assertEqual(res_range.status_code, 200)
        self.assertIn('latitude', res_range.context['form'].errors)

        # Latitude without longitude
        res_pair = self.client.post(
            reverse('weather:manage_locations'),
            {'name': 'Half Coord', 'region': 'Region VII', 'latitude': '10.30000', 'longitude': '', 'is_active': True},
        )
        self.assertEqual(res_pair.status_code, 200)
        self.assertContains(res_pair, 'Provide both latitude and longitude')
        self.assertFalse(SupportedLocation.objects.filter(name='Half Coord').exists())

    def test_admin_record_weather_reading_valid_and_recomputes_severe(self):
        response = self.client.post(
            reverse('weather:manage_readings'),
            {
                'location': self.cebu.pk,
                'temperature_c': '32.0',
                'humidity_pct': '85',
                'rain_probability_pct': '90',
                'wind_speed_kmh': '75.0',
                'condition': WeatherReading.Condition.TYPHOON,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse('weather:manage_readings'))
        self.assertContains(response, 'Flagged as SEVERE')
        reading = WeatherReading.objects.get(location=self.cebu)
        self.assertTrue(reading.is_severe)

        # Updating reading back to normal must clear is_severe (PD2 ISS-01 fix)
        reading.condition = WeatherReading.Condition.SUNNY
        reading.wind_speed_kmh = Decimal('10.0')
        reading.rain_probability_pct = 10
        reading.temperature_c = Decimal('30.0')
        reading.save()
        reading.refresh_from_db()
        self.assertFalse(reading.is_severe)

    def test_admin_record_weather_reading_contradictory_condition_rejected(self):
        # Sunny with 90% rain
        res_sunny = self.client.post(
            reverse('weather:manage_readings'),
            {
                'location': self.cebu.pk,
                'temperature_c': '31.0',
                'humidity_pct': '60',
                'rain_probability_pct': '90',
                'wind_speed_kmh': '10.0',
                'condition': WeatherReading.Condition.SUNNY,
            },
        )
        self.assertEqual(res_sunny.status_code, 200)
        self.assertIn('rain_probability_pct', res_sunny.context['form'].errors)

        # Typhoon with wind speed below 60 km/h
        res_typhoon = self.client.post(
            reverse('weather:manage_readings'),
            {
                'location': self.cebu.pk,
                'temperature_c': '26.0',
                'humidity_pct': '95',
                'rain_probability_pct': '95',
                'wind_speed_kmh': '20.0',
                'condition': WeatherReading.Condition.TYPHOON,
            },
        )
        self.assertEqual(res_typhoon.status_code, 200)
        self.assertIn('wind_speed_kmh', res_typhoon.context['form'].errors)
        self.assertEqual(WeatherReading.objects.count(), 0)


class WeatherAccessControlAndSecurityTests(TestCase):
    def setUp(self):
        self.alice = make_user('alice@example.com', full_name='Alice Santos')
        self.bob = make_user('bob@example.com', full_name='Bob Cruz')
        self.admin = make_user('admin@example.com', role=User.Role.ADMIN, full_name='Admin User')
        self.cebu = SupportedLocation.objects.create(name='Cebu City', region='Central Visayas')
        self.alice_loc = UserLocation.objects.create(user=self.alice, location=self.cebu, nickname='Alice Home')
        self.alice_rule = WeatherAlertRule.objects.create(
            user=self.alice,
            user_location=self.alice_loc,
            metric=WeatherAlertRule.Metric.TEMP,
            threshold_value=Decimal('36.0'),
        )

    def test_weather_views_require_login(self):
        protected_urls = [
            reverse('weather:my_locations'),
            reverse('weather:add_user_location'),
            reverse('weather:edit_user_location', args=[self.alice_loc.pk]),
            reverse('weather:my_alerts'),
            reverse('weather:add_alert_rule'),
            reverse('weather:edit_alert_rule', args=[self.alice_rule.pk]),
            reverse('weather:manage_locations'),
            reverse('weather:manage_readings'),
        ]
        login_url = reverse('accounts:login')
        for url in protected_urls:
            response = self.client.get(url)
            self.assertRedirects(response, f'{login_url}?next={url}', msg_prefix=url)

    def test_user_cannot_access_admin_weather_views(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse('weather:manage_locations')).status_code, 403)
        self.assertEqual(self.client.get(reverse('weather:manage_readings')).status_code, 403)
        self.assertEqual(
            self.client.post(reverse('weather:manage_locations'), {'name': 'Sneaky', 'region': 'R'}).status_code,
            403,
        )

    def test_admin_cannot_access_subscriber_weather_views(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('weather:my_locations')).status_code, 403)
        self.assertEqual(self.client.get(reverse('weather:my_alerts')).status_code, 403)

    def test_user_cannot_edit_or_delete_another_users_location(self):
        self.client.force_login(self.bob)
        edit_get = self.client.get(reverse('weather:edit_user_location', args=[self.alice_loc.pk]))
        self.assertEqual(edit_get.status_code, 404)

        edit_post = self.client.post(
            reverse('weather:edit_user_location', args=[self.alice_loc.pk]),
            {'location': self.cebu.pk, 'nickname': 'Hijacked', 'is_default': True},
        )
        self.assertEqual(edit_post.status_code, 404)

        del_post = self.client.post(reverse('weather:delete_user_location', args=[self.alice_loc.pk]))
        self.assertEqual(del_post.status_code, 404)

        self.alice_loc.refresh_from_db()
        self.assertEqual(self.alice_loc.nickname, 'Alice Home')

    def test_user_cannot_edit_delete_or_bind_another_users_alert_rule(self):
        # Give Bob his own location so add_alert_rule does not redirect him away
        mandaue = SupportedLocation.objects.create(name='Mandaue City', region='Central Visayas')
        UserLocation.objects.create(user=self.bob, location=mandaue, nickname='Bob Place')
        self.client.force_login(self.bob)

        self.assertEqual(self.client.get(reverse('weather:edit_alert_rule', args=[self.alice_rule.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('weather:delete_alert_rule', args=[self.alice_rule.pk])).status_code, 404)
        self.assertTrue(WeatherAlertRule.objects.filter(pk=self.alice_rule.pk).exists())

        # Attempt to create an alert rule referencing Alice's UserLocation ID
        tampered = self.client.post(
            reverse('weather:add_alert_rule'),
            {
                'user_location': self.alice_loc.pk,
                'metric': WeatherAlertRule.Metric.RAIN,
                'threshold_value': '50.0',
                'is_active': True,
            },
        )
        self.assertEqual(tampered.status_code, 200)
        self.assertIn('user_location', tampered.context['form'].errors)
        self.assertEqual(WeatherAlertRule.objects.filter(user=self.bob).count(), 0)

    def test_csrf_enforced_on_weather_post(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.alice)
        response = csrf_client.post(
            reverse('weather:delete_user_location', args=[self.alice_loc.pk]),
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(UserLocation.objects.filter(pk=self.alice_loc.pk).exists())


class WeatherIntegrityAndErrorPageTests(TestCase):
    def setUp(self):
        self.user = make_user('member@example.com', full_name='Member User')
        self.admin = make_user('admin@example.com', role=User.Role.ADMIN, full_name='Admin User')

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
    def test_custom_404_and_500_pages_render_without_debug(self):
        self.client.force_login(self.user)
        response = self.client.get('/weather/nonexistent-page/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertContains(response, 'HTTP 404', status_code=404)

        # Verify standalone 500 template renders cleanly with empty context
        html_500 = render_to_string('500.html', {})
        self.assertIn('HTTP 500', html_500)
        self.assertIn('Something went wrong', html_500)

    def test_database_constraints_and_on_delete_policies(self):
        loc = SupportedLocation.objects.create(name='Cebu City', region='Central Visayas')
        reading = WeatherReading.objects.create(
            location=loc,
            recorded_by=self.admin,
            temperature_c=Decimal('30.0'),
            humidity_pct=70,
            rain_probability_pct=20,
            wind_speed_kmh=Decimal('15.0'),
            condition=WeatherReading.Condition.CLOUDY,
        )

        # PROTECT: cannot delete SupportedLocation while historical readings exist
        with self.assertRaises(ProtectedError):
            loc.delete()

        # SET_NULL: deleting admin preserves historical readings with recorded_by=None
        self.admin.delete()
        reading.refresh_from_db()
        self.assertIsNone(reading.recorded_by)

        # CheckConstraint: invalid temperature blocked at DB level
        with self.assertRaises(IntegrityError), transaction.atomic():
            WeatherReading.objects.create(
                location=loc,
                temperature_c=Decimal('99.0'),
                humidity_pct=50,
                rain_probability_pct=10,
                wind_speed_kmh=Decimal('5.0'),
                condition=WeatherReading.Condition.SUNNY,
            )

        # UniqueConstraint: duplicate alert rule per (user, user_location, metric) blocked at DB level
        ul = UserLocation.objects.create(user=self.user, location=loc)
        WeatherAlertRule.objects.create(
            user=self.user, user_location=ul, metric=WeatherAlertRule.Metric.TEMP, threshold_value=Decimal('35.0')
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            WeatherAlertRule.objects.create(
                user=self.user, user_location=ul, metric=WeatherAlertRule.Metric.TEMP, threshold_value=Decimal('38.0')
            )

    def test_list_pages_avoid_n_plus_one_queries(self):
        for idx in range(5):
            loc = SupportedLocation.objects.create(name=f'City {idx}', region='Central Visayas')
            ul = UserLocation.objects.create(user=self.user, location=loc)
            WeatherReading.objects.create(
                location=loc,
                recorded_by=self.admin,
                temperature_c=Decimal('36.0'),
                humidity_pct=75,
                rain_probability_pct=80,
                wind_speed_kmh=Decimal('30.0'),
                condition=WeatherReading.Condition.RAINY,
            )
            WeatherAlertRule.objects.create(
                user=self.user,
                user_location=ul,
                metric=WeatherAlertRule.Metric.RAIN,
                threshold_value=Decimal('70.0'),
            )

        self.client.force_login(self.user)
        # Session + user auth + UserLocation (select_related) + prefetch readings = 4 queries total for 5 locations
        with self.assertNumQueries(4):
            res_loc = self.client.get(reverse('weather:my_locations'))
        self.assertEqual(res_loc.status_code, 200)

        # Session + user auth + WeatherAlertRule (select_related) + prefetch readings = 4 queries total for 5 rules
        with self.assertNumQueries(4):
            res_alerts = self.client.get(reverse('weather:my_alerts'))
        self.assertEqual(res_alerts.status_code, 200)
        self.assertContains(res_alerts, 'Active Triggered Alerts (5)')
