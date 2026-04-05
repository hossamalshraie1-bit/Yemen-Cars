import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Yemen_Cars1.settings')
django.setup()

from users.models import CustomUser

def create_user(username, password, email, phone, is_staff=False, is_superuser=False, flag=False):
    if CustomUser.objects.filter(username=username).exists():
        CustomUser.objects.filter(username=username).delete()
    
    if CustomUser.objects.filter(phone=phone).exists():
        CustomUser.objects.filter(phone=phone).delete()
        
    user = CustomUser.objects.create_user(
        username=username,
        password=password,
        email=email,
        name=username,
        phone=phone,
        is_staff=is_staff,
        is_superuser=is_superuser,
        is_active=True,
        is_email_verified=True,
        is_phone_verified=True,
        flag=flag
    )
    print(f"Created user: {username} | Phone: {phone} | Staff: {is_staff} | Flag (Verified): {flag}")
    return user

print("Cleaning up old test users...")

# 1. Admin - Verified and Staff
create_user('admin_test', 'Admin@123', 'admin@test.com', '770000001', True, True, True)

# 2. Manager - Not staff, but linked to showroom (will link manually if needed)
create_user('manager_test', 'Manager@123', 'manager@test.com', '770000002', False, False, True)

# 3. Regular User - No staff, No verification yet
create_user('user_test', 'User@123', 'user@test.com', '770000003', False, False, False)

print("All test accounts created successfully.")
