from rest_framework import serializers
from .models import Showroom

# ---------------------------------------------------------
# 1. سيريالايزر القائمة (List View)
# ---------------------------------------------------------
class ShowroomListSerializer(serializers.ModelSerializer):
    """عرض مختصر للمعارض في القائمة العامة"""
    cars_count = serializers.IntegerField(source='cars.count', read_only=True)

    class Meta:
        model = Showroom
        fields = ('id', 'name', 'image', 'logo_url', 'location', 'phone1', 'cars_count', 'is_approved')

    # تحويل الرابط للرابط الخارجي تلقائياً
    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.logo_url:
            ret['image'] = instance.logo_url
        return ret


# ---------------------------------------------------------
# 2. سيريالايزر التفاصيل الكاملة (Detail View)
# ---------------------------------------------------------
class ShowroomDetailSerializer(serializers.ModelSerializer):
    """عرض كامل بيانات المعرض بما في ذلك السجل التجاري"""
    managers = serializers.StringRelatedField(many=True, read_only=True)
    crn_document_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Showroom
        fields = (
            'id', 'name', 'phone1', 'phone2', 
            'location', 'image', 'logo_url', 'crn', 'crn_document_base64', 'crn_document_url', 'created_at', 'managers', 'is_approved'
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if instance.logo_url:
            ret['image'] = instance.logo_url
        return ret

    def get_crn_document_url(self, obj):
        """إذا كان لدينا نسخة Base64 في القاعدة، نرجعها مباشرة كـ Data URI"""
        if obj.crn_document_base64:
            return obj.crn_document_base64
        return None



# ---------------------------------------------------------
# 3. سيريالايزر الإدارة والتعديل (Management Serializer)
# ---------------------------------------------------------
class ShowroomUpdateSerializer(serializers.ModelSerializer):
    """
    السيريالايزر المسؤول عن عمليات التعديل مع تطبيق قيود الأمان:
    - المدير (Superuser): يعدل كل شيء.
    - صاحب المعرض: يعدل التواصل فقط، ويُقفل عليه (الاسم والشعار).
    """
    class Meta:
        model = Showroom
        fields = ('name', 'phone1', 'phone2', 'location', 'image', 'crn')

    def __init__(self, *args, **kwargs):
        super(ShowroomUpdateSerializer, self).__init__(*args, **kwargs)
        
        request = self.context.get('request')
        if request and request.user:
            # إذا كان المستخدم ليس مديراً عاماً للنظام
            if not request.user.is_superuser:
                # جعل الاسم والشعار والسجل التجاري حقولاً للقراءة فقط (لا يمكن تعديلها)
                self.fields['name'].read_only = True
                self.fields['image'].read_only = True
                self.fields['crn'].read_only = True
                
                # إضافة ملاحظة في الـ help_text (اختياري)
                self.fields['name'].help_text = "لا يمكن تغيير الاسم إلا من قبل مدير النظام."
                self.fields['image'].help_text = "تغيير الشعار يتطلب تواصل مع الإدارة."

    # --- التحقق من المدخلات (Validation) ---

    def validate_phone1(self, value):
        if not value.isdigit() or len(value) < 7:
            raise serializers.ValidationError("رقم الهاتف الأول غير صحيح.")
        return value

    def validate_crn(self, value):
        """التأكد من أن السجل التجاري لا يحتوي على رموز غريبة"""
        if not value.isalnum():
            raise serializers.ValidationError("يجب أن يحتوي السجل التجاري على حروف وأرقام فقط.")
        return value

    def validate(self, data):
        """منع ترك الحقول الأساسية فارغة عند التعديل"""
        if 'phone1' in data and not data['phone1']:
            raise serializers.ValidationError({"phone1": "هذا الحقل مطلوب للتواصل."})
        return data


# ---------------------------------------------------------
# 4. سيريالايزر الإنشاء (Admin Only Create)
# ---------------------------------------------------------
class ShowroomCreateSerializer(serializers.ModelSerializer):
    """خاص بمدير النظام لإنشاء معرض جديد من الصفر"""
    class Meta:
        model = Showroom
        fields = '__all__'

    def create(self, validated_data):
        # هنا يمكن إضافة منطق إضافي مثل إرسال بريد إلكتروني ترحيبي للمعرض
        return super().create(validated_data)