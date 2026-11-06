from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User


class RegistrationForm(forms.ModelForm):
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Придумайте пароль",
            "autocomplete": "new-password",
        }),
    )
    password2 = forms.CharField(
        label="Повторите пароль",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Повторите пароль",
            "autocomplete": "new-password",
        }),
    )

    class Meta:
        model = User
        fields = ["name", "surname", "email", "school", "grade"]
        labels = {
            "name": "Имя",
            "surname": "Фамилия",
            "email": "Электронная почта",
            "school": "Учебное заведение",
            "grade": "Класс",
        }
        widgets = {
            "name": forms.TextInput(attrs={
                "placeholder": "Ваше имя",
                "autocomplete": "given-name",
            }),
            "surname": forms.TextInput(attrs={
                "placeholder": "Ваша фамилия",
                "autocomplete": "family-name",
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "example@mail.ru",
                "autocomplete": "email",
            }),
            "school": forms.TextInput(attrs={"placeholder": "Название школы"}),
            "grade": forms.NumberInput(attrs={
                "placeholder": "Например, 9",
                "min": 1,
                "max": 11,
            }),
        }

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"].strip())
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Этот адрес электронной почты уже зарегистрирован.")
        return email

    def clean_grade(self):
        grade = self.cleaned_data.get("grade")
        if grade is not None and not 1 <= grade <= 11:
            raise ValidationError("Укажите класс от 1 до 11.")
        return grade

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password2 = cleaned_data.get("password2")

        if password and password2 and password != password2:
            self.add_error("password2", "Пароли не совпадают.")

        if password:
            try:
                validate_password(password)
            except ValidationError as error:
                self.add_error("password", error)
        return cleaned_data

    def save(self, commit=True):
        user = User(
            email=self.cleaned_data["email"],
            name=self.cleaned_data["name"],
            surname=self.cleaned_data["surname"],
            school=self.cleaned_data.get("school", ""),
            grade=self.cleaned_data.get("grade"),
        )
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(
        label="Электронная почта",
        widget=forms.EmailInput(attrs={
            "placeholder": "example@mail.ru",
            "autocomplete": "email",
        }),
    )
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={
            "placeholder": "Введите пароль",
            "autocomplete": "current-password",
        }),
    )

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email", "").strip()
        password = cleaned_data.get("password")

        if email and password:
            # Email ищется без учёта регистра, затем передаётся в backend
            # в том виде, в котором он хранится в базе.
            user_record = User.objects.filter(email__iexact=email).first()
            user = None
            if user_record is not None:
                user = authenticate(
                    request=self.request,
                    email=user_record.email,
                    password=password,
                )

            if user is None:
                raise ValidationError("Неверная электронная почта или пароль.")
            if not user.is_active:
                raise ValidationError("Ваш аккаунт заблокирован.")

            cleaned_data["user"] = user
        return cleaned_data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["name", "surname", "email", "phone", "school", "grade", "avatar"]
        labels = {
            "name": "Имя",
            "surname": "Фамилия",
            "email": "Электронная почта",
            "phone": "Телефон",
            "school": "Школа",
            "grade": "Класс",
            "avatar": "Фотография профиля",
        }
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Ваше имя"}),
            "surname": forms.TextInput(attrs={"placeholder": "Ваша фамилия"}),
            "email": forms.EmailInput(attrs={"placeholder": "Email"}),
            "phone": forms.TextInput(attrs={"placeholder": "+7..."}),
            "school": forms.TextInput(attrs={"placeholder": "Название школы"}),
            "grade": forms.NumberInput(attrs={"min": 1, "max": 11}),
            "avatar": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"].strip())
        exists = User.objects.filter(email__iexact=email).exclude(
            pk=self.instance.pk
        ).exists()
        if exists:
            raise ValidationError("Этот Email уже используется.")
        return email

    def clean_grade(self):
        grade = self.cleaned_data.get("grade")
        if grade is not None and not 1 <= grade <= 11:
            raise ValidationError("Класс должен быть от 1 до 11.")
        return grade

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and hasattr(avatar, "size") and avatar.size > 5 * 1024 * 1024:
            raise ValidationError("Размер изображения не должен превышать 5 МБ.")
        return avatar
