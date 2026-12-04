from django.contrib import admin

from .models import SupportedLocation, UserLocation, WeatherAlertRule, WeatherReading


@admin.register(SupportedLocation)
class SupportedLocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'region', 'latitude', 'longitude', 'is_active', 'created_at')
    list_filter = ('is_active', 'region')
    search_fields = ('name', 'region')


@admin.register(UserLocation)
class UserLocationAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'nickname', 'is_default', 'created_at')
    list_filter = ('is_default',)
    search_fields = ('user__email', 'location__name', 'nickname')
    list_select_related = ('user', 'location')


@admin.register(WeatherReading)
class WeatherReadingAdmin(admin.ModelAdmin):
    list_display = (
        'location',
        'temperature_c',
        'humidity_pct',
        'rain_probability_pct',
        'wind_speed_kmh',
        'condition',
        'is_severe',
        'recorded_by',
        'recorded_at',
    )
    list_filter = ('condition', 'is_severe', 'location')
    list_select_related = ('location', 'recorded_by')


@admin.register(WeatherAlertRule)
class WeatherAlertRuleAdmin(admin.ModelAdmin):
    list_display = ('user', 'user_location', 'metric', 'threshold_value', 'is_active', 'created_at')
    list_filter = ('metric', 'is_active')
    search_fields = ('user__email', 'user_location__location__name')
    list_select_related = ('user', 'user_location__location')
