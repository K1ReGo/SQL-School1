class TrainerRouter:

    def db_for_read(self, model, **hints):
        if model._meta.app_label == "trainer":
            return "trainer"
        return None

    def db_for_write(self, model, **hints):
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == "default"