from django.db import migrations

ABOUT = (
    "राजपूती परिधान: Exquisite Rajputi Poshak & Ethnic Wear.\n\n"
    "शाही पोशाक, दुल्हन पोशाक एवं कॉटन संग्रह। हमारे यहाँ कॉटन सूट, पोशाक, दुल्हन पोशाक, कॉटन जोड़ एवं सभी प्रकार की ओढ़नी उपलब्ध है।\n\n"
    "Our showroom is at Bajrang Colony, Kannod Road, Ashta (M.P.)."
)


def fill(apps, schema_editor):
    """Load the shop's real details (from its own banner) unless the shopkeeper already customised the row."""
    Shop = apps.get_model("core", "ShopProfile")
    shop, _ = Shop.objects.get_or_create(pk=1)
    if shop.shop_name not in ("Rajputi Paridhan", "Rajputi Showroom") or shop.about_text or shop.address:
        return
    shop.shop_name = "Rajputi Paridhan"
    shop.shop_name_hindi = "राजपूती परिधान"
    shop.tagline = "Exquisite Rajputi Poshak & Ethnic Wear"
    shop.tagline_hindi = "शाही पोशाक, दुल्हन पोशाक एवं कॉटन संग्रह"
    shop.owner_name = "प्रो. सुरेन्द्र सिंह जादौन"
    shop.phone = "6265585783"
    shop.phone_secondary = "9753300334"
    shop.whatsapp_number = "916265585783"
    shop.address = "बजरंग कॉलोनी, कन्नौद रोड, आष्टा (म.प्र.)"
    shop.instagram_url = "https://www.instagram.com/rajputiparidhanmp37"
    shop.whatsapp_group_url = "https://chat.whatsapp.com/LAoHBXGAm3o07uBYuPDsyv"
    shop.maps_url = "https://maps.app.goo.gl/Y7zR9RemuP41q1aF6"
    shop.maps_embed_url = "https://www.google.com/maps?q=RAJPUTI+PARIDHAN+ASHTA,+Kannod+Rd,+Bajrang+Colony,+Ashta,+Madhya+Pradesh+466116&output=embed"
    shop.about_text = ABOUT
    shop.save()


class Migration(migrations.Migration):
    dependencies = [("core", "0002_shopprofile_maps_url_shopprofile_owner_name_and_more")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
