from django import forms
from .models import SupportedLocation, UserLocation, WeatherAlertRule, WeatherReading


class SupportedLocationForm(forms.ModelForm):
    class Meta:
        model = SupportedLocation
        fields = ('name', 'region', 'latitude', 'longitude', 'is_active')

    def clean_name(self):
        name = ' '.join(self.cleaned_data['name'].split())
        if len(name) < 2:
            raise forms.ValidationError('Location name must be at least 2 characters.')
        qs = SupportedLocation.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('This location is already registered in Weather Universe.')
        return name

    def clean_region(self):
        region = ' '.join(self.cleaned_data['region'].split())
        if len(region) < 2:
            raise forms.ValidationError('Region name must be at least 2 characters.')
        return region

    def clean_latitude(self):
        lat = self.cleaned_data.get('latitude')
        if lat is not None and not (-90 <= lat <= 90):
            raise forms.ValidationError('Latitude must be between -90 and 90 degrees.')
        return lat

    def clean_longitude(self):
        lon = self.cleaned_data.get('longitude')
        if lon is not None and not (-180 <= lon <= 180):
            raise forms.ValidationError('Longitude must be between -180 and 180 degrees.')
        return lon

    def clean(self):
        cleaned = super().clean()
        lat = cleaned.get('latitude')
        lon = cleaned.get('longitude')
        if (lat is None) != (lon is None):
            raise forms.ValidationError('Provide both latitude and longitude, or leave both blank.')
        return cleaned


class UserLocationForm(forms.ModelForm):
    class Meta:
        model = UserLocation
        fields = ('location', 'nickname', 'is_default')

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields['location'].queryset = SupportedLocation.objects.filter(is_active=True)
        self.fields['nickname'].widget.attrs.update(placeholder='e.g., Home, University, Office')

    def clean_location(self):
        location = self.cleaned_data['location']
        if not location.is_active:
            raise forms.ValidationError('Selected location is currently inactive.')
        qs = UserLocation.objects.filter(user=self.user, location=location)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('You are already monitoring this location.')
        return location

    def clean_nickname(self):
        return ' '.join(self.cleaned_data.get('nickname', '').split())


class WeatherReadingForm(forms.ModelForm):
    class Meta:
        model = WeatherReading
        fields = (
            'location',
            'temperature_c',
            'humidity_pct',
            'rain_probability_pct',
            'wind_speed_kmh',
            'condition',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['location'].queryset = SupportedLocation.objects.filter(is_active=True)

    def clean_location(self):
        location = self.cleaned_data['location']
        if not location.is_active:
            raise forms.ValidationError('Cannot record readings for an inactive location.')
        return location

    def clean_temperature_c(self):
        temp = self.cleaned_data['temperature_c']
        if not (-50 <= temp <= 60):
            raise forms.ValidationError('Temperature must be between -50.0°C and 60.0°C.')
        return temp

    def clean_humidity_pct(self):
        humidity = self.cleaned_data['humidity_pct']
        if not (0 <= humidity <= 100):
            raise forms.ValidationError('Humidity must be between 0% and 100%.')
        return humidity

    def clean_rain_probability_pct(self):
        rain = self.cleaned_data['rain_probability_pct']
        if not (0 <= rain <= 100):
            raise forms.ValidationError('Rain probability must be between 0% and 100%.')
        return rain

    def clean_wind_speed_kmh(self):
        wind = self.cleaned_data['wind_speed_kmh']
        if not (0 <= wind <= 400):
            raise forms.ValidationError('Wind speed must be between 0.0 and 400.0 km/h.')
        return wind

    def clean(self):
        cleaned = super().clean()
        condition = cleaned.get('condition')
        rain = cleaned.get('rain_probability_pct')
        wind = cleaned.get('wind_speed_kmh')

        if condition == WeatherReading.Condition.SUNNY and rain is not None and rain >= 70:
            self.add_error(
                'rain_probability_pct',
                'Sunny / Clear condition cannot have a rain probability of 70% or higher.',
            )
        if (
            condition in (
                WeatherReading.Condition.RAINY,
                WeatherReading.Condition.THUNDERSTORM,
                WeatherReading.Condition.TYPHOON,
            )
            and rain is not None
            and rain == 0
        ):
            self.add_error(
                'rain_probability_pct',
                'Rainy, Thunderstorm, and Typhoon conditions must have a rain probability above 0%.',
            )
        if condition == WeatherReading.Condition.TYPHOON and wind is not None and wind < 60:
            self.add_error(
                'wind_speed_kmh',
                'Typhoon / Severe Storm condition requires a wind speed of at least 60 km/h.',
            )
        return cleaned


class WeatherAlertRuleForm(forms.ModelForm):
    class Meta:
        model = WeatherAlertRule
        fields = ('user_location', 'metric', 'threshold_value', 'is_active')

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields['user_location'].queryset = UserLocation.objects.filter(user=user).select_related('location')
        self.fields['user_location'].label = 'Saved Location'

    def clean_user_location(self):
        user_loc = self.cleaned_data['user_location']
        if self.user is None or user_loc.user_id != self.user.pk:
            raise forms.ValidationError('You can only create alert rules for your own saved locations.')
        return user_loc

    def clean(self):
        cleaned = super().clean()
        user_loc = cleaned.get('user_location')
        metric = cleaned.get('metric')
        val = cleaned.get('threshold_value')
        if metric and val is not None:
            if metric == WeatherAlertRule.Metric.RAIN and not (0 <= val <= 100):
                self.add_error('threshold_value', 'Rain probability threshold must be between 0% and 100%.')
            elif metric == WeatherAlertRule.Metric.TEMP and not (-20 <= val <= 55):
                self.add_error('threshold_value', 'Temperature threshold must be between -20°C and 55°C.')
            elif metric == WeatherAlertRule.Metric.WIND and not (0 <= val <= 350):
                self.add_error('threshold_value', 'Wind speed threshold must be between 0 and 350 km/h.')

        if self.user and user_loc and metric:
            qs = WeatherAlertRule.objects.filter(
                user=self.user,
                user_location=user_loc,
                metric=metric,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'You already have an alert rule for this location and metric. Edit the existing rule instead.'
                )
        return cleaned
