import io
import random
import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.files.base import ContentFile
from django.db import models
from PIL import Image, ImageDraw, ImageFont


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("is_active", True)
        extra.setdefault("name", "Admin")
        extra.setdefault("surname", "Admin")
        extra.setdefault("phone", "+70000000000")
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=124)
    surname = models.CharField(max_length=124)
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    phone = models.CharField(max_length=12, blank=True)
    school = models.CharField(max_length=200, blank=True)
    grade = models.PositiveSmallIntegerField(null=True, blank=True)  # класс
    points = models.IntegerField(default=0)                          # очки
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "surname"]

    class Meta:
        ordering = ["-points"]

    def save(self, *args, **kwargs):
        if not self.avatar:
            self.avatar = self._generate_avatar()
        super().save(*args, **kwargs)

    def _generate_avatar(self):
        letter = (self.name[:1] or "U").upper()
        bg = (random.randint(180, 230), random.randint(180, 230), random.randint(180, 230))
        img = Image.new("RGB", (200, 200), bg)
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 120)
        except OSError:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), letter, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((200 - w) / 2 - bbox[0], (200 - h) / 2 - bbox[1]),
                  letter, fill=(40, 40, 40), font=font)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return ContentFile(buf.getvalue(), name=f"{uuid.uuid4()}.png")

    def __str__(self):
        return f"{self.name} {self.surname}"