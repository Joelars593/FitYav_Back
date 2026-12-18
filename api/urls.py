from django.urls import path
from .views import (
    AnalyzeFoodPhotoView,
    AvatarView,
    DashboardView,
    HealthView,
    LoginView,
    LogoutView,
    MeasurementDetailView,
    MeasurementListCreateView,
    ProfileView,
    RecordDetailView,
    RecordListCreateView,
    RefreshView,
    RegisterView,
)

urlpatterns = [
    path('health', HealthView.as_view(), name='health'),
    path('auth/register', RegisterView.as_view(), name='register'),
    path('auth/login', LoginView.as_view(), name='login'),
    path('auth/refresh', RefreshView.as_view(), name='refresh'),
    path('auth/logout', LogoutView.as_view(), name='logout'),
    path('records/dashboard', DashboardView.as_view(), name='dashboard'),
    path('records/nutrition/analyze-photo', AnalyzeFoodPhotoView.as_view(), name='analyze-photo'),
    path('records/<str:tabla>', RecordListCreateView.as_view(), name='record-list'),
    path('records/<str:tabla>/<str:record_id>', RecordDetailView.as_view(), name='record-detail'),
    path('profile', ProfileView.as_view(), name='profile'),
    path('profile/measurements', MeasurementListCreateView.as_view(), name='measurements'),
    path('profile/measurements/<str:measurement_id>', MeasurementDetailView.as_view(), name='measurement-detail'),
    path('profile/avatar', AvatarView.as_view(), name='avatar'),
]