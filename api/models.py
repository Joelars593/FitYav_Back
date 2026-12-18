import uuid
from django.conf import settings
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=120, null=True, blank=True)
    username = models.CharField(max_length=30, unique=True, null=True, blank=True)
    bio = models.CharField(max_length=200, null=True, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=10, null=True, blank=True)
    height_cm = models.FloatField(null=True, blank=True)
    target_weight_kg = models.FloatField(null=True, blank=True)
    activity_level = models.CharField(max_length=20, default='moderate')
    goal = models.CharField(max_length=20, default='maintain')
    weight_unit = models.CharField(max_length=4, default='kg')
    daily_step_goal = models.PositiveIntegerField(default=8000)
    daily_water_goal_ml = models.PositiveIntegerField(default=2500)
    daily_active_minutes_goal = models.PositiveIntegerField(default=45)
    avatar_url = models.TextField(null=True, blank=True)
    avatar_path = models.CharField(max_length=255, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class BodyMeasurement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='measurements')
    weight_kg = models.FloatField()
    body_fat_pct = models.FloatField(null=True, blank=True)
    muscle_mass_kg = models.FloatField(null=True, blank=True)
    chest_cm = models.FloatField(null=True, blank=True)
    waist_cm = models.FloatField(null=True, blank=True)
    hip_cm = models.FloatField(null=True, blank=True)
    arm_cm = models.FloatField(null=True, blank=True)
    thigh_cm = models.FloatField(null=True, blank=True)
    calf_cm = models.FloatField(null=True, blank=True)
    neck_cm = models.FloatField(null=True, blank=True)
    notes = models.CharField(max_length=300, blank=True, default='')
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-recorded_at']


class StrengthRoutine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='strength_routines')
    name = models.CharField(max_length=120)
    exercises = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class StrengthWorkout(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='strength_workouts')
    routine_id = models.CharField(max_length=100, null=True, blank=True)
    routine_name = models.CharField(max_length=120)
    duration_seconds = models.PositiveIntegerField(default=0)
    total_volume_kg = models.FloatField(default=0)
    completed_sets = models.PositiveIntegerField(default=0)
    exercises_log = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class CardioRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cardio_records')
    activity_name = models.CharField(max_length=120)
    duration_min = models.PositiveIntegerField()
    distance_km = models.FloatField(default=0)
    calories = models.PositiveIntegerField(default=0)
    intensity = models.CharField(max_length=10)
    notes = models.CharField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class NutritionHydrationRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='nutrition_records')
    entry_type = models.CharField(max_length=20)
    title = models.CharField(max_length=160)
    meal_time = models.CharField(max_length=20)
    water_ml = models.PositiveIntegerField(default=0)
    calories = models.PositiveIntegerField(default=0)
    protein_g = models.FloatField(default=0)
    carbs_g = models.FloatField(default=0)
    fat_g = models.FloatField(default=0)
    notes = models.CharField(max_length=500, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class DailyStepLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='step_logs')
    step_date = models.DateField()
    steps = models.PositiveIntegerField(default=0)
    goal = models.PositiveIntegerField(default=8000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-step_date']
        constraints = [
            models.UniqueConstraint(fields=['user', 'step_date'], name='unique_user_step_date'),
        ]


class FoodCatalogItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name='food_items')
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=20, default='Snack')
    serving_label = models.CharField(max_length=60, default='1 porción')
    serving_grams = models.FloatField(null=True, blank=True)
    calories = models.PositiveIntegerField(default=0)
    protein_g = models.FloatField(default=0)
    carbs_g = models.FloatField(default=0)
    fat_g = models.FloatField(default=0)
    is_custom = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_custom', 'name']