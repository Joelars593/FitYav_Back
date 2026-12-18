from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from api.models import FoodCatalogItem, Profile

User = get_user_model()

BASE_FOODS = [
    ('Pechuga de pollo a la plancha', 'Almuerzo', '150 g', 150, 248, 46.0, 0.0, 5.4),
    ('Arroz blanco cocido', 'Almuerzo', '1 taza', 158, 205, 4.3, 45.0, 0.4),
    ('Huevo cocido', 'Desayuno', '1 unidad', 50, 78, 6.3, 0.6, 5.3),
    ('Avena en hojuelas', 'Desayuno', '40 g', 40, 152, 5.3, 27.0, 2.7),
    ('Banano mediano', 'Snack', '1 unidad', 118, 105, 1.3, 27.0, 0.4),
    ('Agua natural', 'Hidratación', '1 vaso (250 ml)', 250, 0, 0.0, 0.0, 0.0),
]


class Command(BaseCommand):
    def handle(self, *args, **options):
        user_group, _ = Group.objects.get_or_create(name='usuario')
        admin_group, _ = Group.objects.get_or_create(name='administrador')

        demo_email = 'demo@fityav.ec'
        if not User.objects.filter(email=demo_email).exists():
            demo_user = User.objects.create_user(
                username=demo_email,
                email=demo_email,
                password='FitYav2026!',
                first_name='Usuario Demo',
            )
            demo_user.groups.add(user_group)
            Profile.objects.create(user=demo_user, full_name='Usuario Demo')

        admin_email = 'admin@fityav.ec'
        if not User.objects.filter(email=admin_email).exists():
            admin_user = User.objects.create_superuser(
                username=admin_email,
                email=admin_email,
                password='AdminFitYav2026!',
                first_name='Administrador FitYav',
            )
            admin_user.groups.add(admin_group)
            Profile.objects.create(user=admin_user, full_name='Administrador FitYav')

        for name, category, serving_label, grams, cal, prot, carbs, fat in BASE_FOODS:
            FoodCatalogItem.objects.get_or_create(
                user=None,
                is_custom=False,
                name=name,
                defaults={
                    'category': category,
                    'serving_label': serving_label,
                    'serving_grams': grams,
                    'calories': cal,
                    'protein_g': prot,
                    'carbs_g': carbs,
                    'fat_g': fat,
                },
            )