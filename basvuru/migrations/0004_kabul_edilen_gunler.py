from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("basvuru", "0003_iletisim_epostasi")]

    operations = [
        migrations.RemoveField(model_name="basvuru", name="onceki_staj"),
        migrations.AddField(
            model_name="basvuru", name="onceki_gun_1",
            field=models.PositiveSmallIntegerField(blank=True, null=True, verbose_name="kabul edilen Staj I günü")),
        migrations.AddField(
            model_name="basvuru", name="onceki_gun_2",
            field=models.PositiveSmallIntegerField(blank=True, null=True, verbose_name="kabul edilen Staj II günü")),
    ]
