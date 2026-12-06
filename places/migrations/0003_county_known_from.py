from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("places", "0002_draft_places"),
    ]

    operations = [
        # A place saved before this has no county: "" until staff choose one,
        # which the admin then requires.
        migrations.AddField(
            model_name="curatedplace",
            name="county",
            field=models.CharField(
                choices=[
                    ("zagrebacka", "Zagreb County"),
                    ("krapinsko-zagorska", "Krapina-Zagorje County"),
                    ("sisacko-moslavacka", "Sisak-Moslavina County"),
                    ("karlovacka", "Karlovac County"),
                    ("varazdinska", "Varaždin County"),
                    ("koprivnicko-krizevacka", "Koprivnica-Križevci County"),
                    ("bjelovarsko-bilogorska", "Bjelovar-Bilogora County"),
                    ("primorsko-goranska", "Primorje-Gorski Kotar County"),
                    ("licko-senjska", "Lika-Senj County"),
                    ("viroviticko-podravska", "Virovitica-Podravina County"),
                    ("pozesko-slavonska", "Požega-Slavonia County"),
                    ("brodsko-posavska", "Brod-Posavina County"),
                    ("zadarska", "Zadar County"),
                    ("osjecko-baranjska", "Osijek-Baranja County"),
                    ("sibensko-kninska", "Šibenik-Knin County"),
                    ("vukovarsko-srijemska", "Vukovar-Srijem County"),
                    ("splitsko-dalmatinska", "Split-Dalmatia County"),
                    ("istarska", "Istria County"),
                    ("dubrovacko-neretvanska", "Dubrovnik-Neretva County"),
                    ("medimurska", "Međimurje County"),
                    ("grad-zagreb", "City of Zagreb"),
                ],
                default="",
                max_length=22,
                verbose_name="county",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="curatedplace",
            name="known_from",
            field=models.CharField(
                choices=[
                    ("website", "Its own website"),
                    ("register", "The Ministry of Agriculture's register only"),
                ],
                default="website",
                help_text="Internal. What the sources are, for a place nobody has phoned.",
                max_length=10,
                verbose_name="known from",
            ),
        ),
        migrations.AlterField(
            model_name="curatedplace",
            name="name",
            field=models.CharField(max_length=200, verbose_name="name"),
        ),
    ]
