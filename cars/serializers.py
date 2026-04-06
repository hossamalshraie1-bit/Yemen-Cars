from rest_framework import serializers
from .models import Car, CarImage
from users.serializers import UserProfileSerializer # لاستخدامه في بيانات المالك

# ---------------------------------------------------------
# 1. سيريالايزر الصور (الصفة متعددة القيم)
# ---------------------------------------------------------
class CarImageSerializer(serializers.ModelSerializer):
    car = serializers.PrimaryKeyRelatedField(queryset=Car.objects.all())

    class Meta:
        model = CarImage
        fields = ('id', 'car', 'image', 'image_base64') # أعدنا حقل image لاستقبال الملفات

    # إرسال النص المشفر كـ "صورة" لكي يقرأها التطبيق فوراً
    def to_representation(self, instance):
        ret = super().to_representation(instance)
        # نضع بيانات الـ Base64 في حقل الـ image لكي لا نغير كود الفرونت اند
        ret['image'] = instance.image_base64
        return ret




# ---------------------------------------------------------
# 2. سيريالايزر القائمة المختصرة (List View)
# ---------------------------------------------------------
class CarListSerializer(serializers.ModelSerializer):
    """لعرض بيانات سريعة في صفحات البحث والقائمة الرئيسية"""
    main_image = serializers.SerializerMethodField()
    images = CarImageSerializer(many=True, read_only=True)
    showroom_name = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = (
            'id', 'name', 'model', 'type', 'price',
            'color', 'main_image', 'images', 'showroom_name',
            'owner_name', 'is_negotiable', 'showroom', 'owner', 'status'
        )

    def get_main_image(self, obj):
        """جلب أول صورة مخزنة في القاعدة كـ Base64"""
        first_image = obj.images.first()
        if first_image:
            # 1. الأولوية المطلقة للبيانات المخزنة نصياً في القاعدة (Base64)
            if first_image.image_base64:
                return first_image.image_base64
            
            # 2. كخيار أخير: التحقق من وجود ملف في السيرفر (Render)
            if first_image.image:
                try:
                    # نتأكد برمجياً أن الملف موجود فعلاً وليس مجرد اسم في القاعدة
                    if first_image.image.storage.exists(first_image.image.name):
                        request = self.context.get('request')
                        if request:
                            return request.build_absolute_uri(first_image.image.url)
                        return first_image.image.url
                except Exception:
                    pass
        
        # إذا وصلنا هنا، يعني "لا توجد صورة حقيقية" بتاتاً
        return None


    def get_showroom_name(self, obj):
        if obj.showroom:
            return obj.showroom.name
        return "Yemen Cars"

    def get_owner_name(self, obj):
        if not obj.showroom:
            return "Yemen Cars"
        return obj.owner.name if obj.owner else "غير محدد"

# ---------------------------------------------------------
# 3. سيريالايزر التفاصيل الكاملة (Detail View)
# ---------------------------------------------------------
class CarDetailSerializer(serializers.ModelSerializer):
    """لعرض كافة بيانات السيارة الفنية وصورها المتعددة"""
    images = CarImageSerializer(many=True, read_only=True)
    main_image = serializers.SerializerMethodField()
    showroom_name = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()
    
    # بيانات إضافية من المعرض أو المالك
    showroom_details = serializers.SerializerMethodField()
    owner_details = serializers.SerializerMethodField()

    class Meta:
        model = Car
        fields = '__all__' # عرض كافة الحقول المستخرجة من ERD

    def get_main_image(self, obj):
        first_image = obj.images.first()
        if first_image:
            if first_image.image_base64:
                return first_image.image_base64
            return first_image.image.url if first_image.image else None
        return None


    def get_showroom_name(self, obj):
        return obj.showroom.name if obj.showroom else None

    def get_owner_name(self, obj):
        return obj.owner.name if obj.owner else "غير محدد"

    def get_showroom_details(self, obj):
        if obj.showroom:
            return {
                "id": obj.showroom.id,
                "name": obj.showroom.name,
                "location": obj.showroom.location,
                "phone": obj.showroom.phone1
            }
        return {
            "id": 1,
            "name": "Yemen Cars",
            "location": "إدارة المنصة - صنعاء",
            "phone": "00967770000000"
        }

    def get_owner_details(self, obj):
        if not obj.showroom and obj.owner:
            # إخفاء بيانات المالك الفردي وعرض بيانات المنصة
            return {
                "name": "Yemen Cars",
                "phone": "00967770000000" # رقم المنصة الافتراضي
            }
        elif obj.owner:
            # إذا توفر مالك مع المعرض (نادراً)
            return {
                "name": obj.owner.name,
                "phone": obj.owner.phone
            }
        return None


# ---------------------------------------------------------
# 4. سيريالايزر الإضافة والتعديل (Create/Update)
# ---------------------------------------------------------
class CarCreateUpdateSerializer(serializers.ModelSerializer):
    """للتعامل مع العمليات البرمجية POST, PUT, PATCH"""
    
    class Meta:
        model = Car
        fields = (
            'id','name', 'type', 'model', 'price', 'color', 
            'description', 'is_negotiable', 'customs', 
            'gasoline_type', 'drive_type', 'import_status', 
            'showroom', 'owner', 'status'
        )

    # التحقق من صحة البيانات (Validation Logic)
    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("السعر يجب أن يكون أكبر من صفر.")
        return value

    def validate(self, data):
        # المنطق: السيارة يجب أن تتبع إما لمعرض أو لمالك فردي.
        # إذا كان تحديثاً جزئياً (Partial Update)، نأخذ القيم الموجودة مسبقاً في حال لم تُرسل
        showroom = data.get('showroom')
        owner = data.get('owner')
        
        # إذا كان هناك كائن موجود (تحديث)
        if self.instance:
            if 'showroom' not in data:
                showroom = self.instance.showroom
            if 'owner' not in data:
                owner = self.instance.owner

        if not showroom and not owner:
            raise serializers.ValidationError(
                "يجب تحديد مالك للسيارة (إما معرض أو مستخدم)."
            )
        
        if showroom and owner:
            raise serializers.ValidationError(
                "لا يمكن للسيارة أن تتبع لمعرض ومالك فردي في نفس الوقت."
            )

        return data

    def create(self, validated_data):
        # منطق إضافي عند الحاجة (مثل ربط المالك تلقائياً بالمستخدم الحالي)
        return super().create(validated_data)