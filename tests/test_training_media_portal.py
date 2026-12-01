from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image
import pytest

from app import create_app
from database import training_artwork, training_portal
from database.admin_users import create_admin
from database.database import get_db
from database.training_media import add_version, asset, get_version
from security.rate_limit import _events


@pytest.fixture
def portal(tmp_path):
    settings = {"TESTING":True,"DATABASE":str(tmp_path/"portal.db")}
    app = create_app(settings)
    with app.app_context():
        accounts = {role:create_admin(role,"TrainingExample#9",role)
                    for role in ("super_admin","admin","content_editor","viewer")}
    _events.clear()
    return app,settings,accounts


def signin(client, accounts, role):
    with client.session_transaction() as session:
        session["admin_user_id"] = accounts[role]
        session["csrf_token"] = "media-test"


def post(client, url, **data):
    return client.post(url,data={"csrf_token":"media-test",**data})


def picture(format="PNG"):
    stream = BytesIO()
    Image.new("RGBA",(32,24),(70,130,85,255)).save(stream,format)
    return stream.getvalue()


def upload(client, blob, name):
    return post(client,"/admin/media/",files=(BytesIO(blob),name))


def transition(client, asset_id, action, **values):
    return post(client,"/admin/media/actions",assets=asset_id,action=action,**values)


def last_asset(app):
    with app.app_context():
        return asset(get_db().execute("SELECT max(id) FROM media_assets").fetchone()[0])


def test_training_replaces_public_learning_and_has_managed_sections(portal):
    app,_,accounts = portal
    visitor = app.test_client()
    response = visitor.get("/training")
    assert response.status_code == 200
    assert b"Empowering Talent" in response.data
    assert response.data.count(b'class="tp-step"') == 9
    assert b"Professional Training" in response.data and b"Corporate Training Solutions" in response.data
    assert b"Applications Open" not in response.data
    for old in ("/courses","/courses/old","/training.html","/training/old/lesson/one/two"):
        redirect = visitor.get(old)
        assert redirect.status_code == 301 and urlsplit(redirect.location).path == "/training"
    assert visitor.get("/training/old/download/course_notes/0").status_code == 404
    assert visitor.get("/training/old/lesson-media/block/v1").status_code == 404
    signin(visitor,accounts,"super_admin")
    assert b"Cybersecurity Fundamentals" in visitor.get("/admin/training/?kind=domain&status=draft").data
    assert b"SOC Analyst Internship" in visitor.get("/admin/training/?kind=internship").data


def test_permissions_guard_routes_and_configurables(portal):
    app,_,accounts=portal
    client=app.test_client()
    assert client.get("/admin/media/").status_code==302
    signin(client,accounts,"viewer")
    assert client.get("/admin/media/").status_code==200
    assert client.get("/admin/media/1/preview/1").status_code==200
    assert upload(client,picture(),"a.png").status_code==403
    assert client.get("/admin/media/1/download/1/original").status_code==403
    assert client.get("/admin/enquiries").status_code==403
    signin(client,accounts,"content_editor")
    assert upload(client,picture(),"editor.png").status_code==303
    item=last_asset(app)
    assert transition(client,item["id"],"publish").status_code==403
    assert client.get("/admin/media/permissions").status_code==403
    assert client.get(f"/admin/media/{item['id']}/download/{item['version']}/original").status_code==403
    signin(client,accounts,"admin")
    assert client.get("/admin/media/audit").status_code==200
    assert client.get("/admin/training/enquiries").status_code==403
    assert transition(client,item["id"],"bulk_archive",confirm=1).status_code==403
    assert transition(client,item["id"],"purge",confirm=1).status_code==403
    signin(client,accounts,"super_admin")
    assert post(client,"/admin/media/permissions",type="update",role="content_editor",
                admin_id=accounts["content_editor"],perm_download="allow",perm_publish="allow").status_code==303
    assert post(client,"/admin/media/permissions",type="update",role="admin",
                admin_id=accounts["admin"],perm_bulk="allow").status_code==303
    signin(client,accounts,"content_editor")
    assert client.get(f"/admin/media/{item['id']}/download/{item['version']}/original").data==picture()
    assert transition(client,item["id"],"publish").status_code==403
    signin(client,accounts,"admin")
    assert transition(client,item["id"],"bulk_archive",confirm=1).status_code==303
    with app.app_context():
        assert asset(item["id"])["archived"]


def test_media_validation_preserves_original_and_rejects_unsafe_svg(portal):
    app,_,accounts=portal
    client=app.test_client()
    signin(client,accounts,"super_admin")
    before=last_asset(app)["id"]
    assert upload(client,b"not a png","forged.png").status_code==303
    assert upload(client,b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><script/></svg>',"bad.svg").status_code==303
    assert upload(client,picture(),"image.exe").status_code==303
    assert last_asset(app)["id"]==before
    svg=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><rect width="12" height="12" fill="#123456"/></svg>'
    upload(client,svg,"good.svg")
    item=last_asset(app)
    path=f"/admin/media/{item['id']}"
    assert post(client,path,operation="preview",version=item["version"],name="Icon",color="#156a32",width=48,height=48).status_code==200
    assert post(client,path,operation="save",version=item["version"],name="Icon renamed",color="#156a32",width=48,height=48).status_code==303
    new=last_asset(app)
    assert client.get(f"{path}/download/{new['version']}/original").data==svg
    assert b"#156a32" in client.get(f"{path}/download/{new['version']}/optimized").data
    assert client.post(path,data={"name":"Missing csrf"}).status_code==400


def test_publish_rollback_replacement_archive_and_persistence(portal):
    app,settings,accounts=portal
    client=app.test_client()
    signin(client,accounts,"super_admin")
    upload(client,picture(),"test.png")
    item=last_asset(app)
    identifier,version=item["id"],item["version"]
    path=f"/admin/media/{identifier}"
    attach=f"/training/media/{identifier}/{version}"
    assert client.get(attach).status_code==404
    transition(client,identifier,"publish",expected_version=version)
    assert client.get(attach).status_code==404
    with app.app_context():
        hero=get_db().execute("SELECT * FROM training_records WHERE kind='section' AND slug='hero'").fetchone()
    form={"slug":"hero","name":hero["name"],"description":hero["description"],"position":0,"status":"published",
          "revision":hero["revision"],"slot_visual":"select","media_visual":identifier}
    assert post(client,f"/admin/training/edit/{hero['id']}",**form).status_code==303
    assert client.get(attach).status_code==200
    post(client,path,operation="save",version=version,name="Cropped media",width=20,height=18,fit="cover",
         crop_x=0,crop_y=0,crop_w=75,crop_h=75,rotation=90)
    edited=last_asset(app)
    assert edited["settings"]["dimensions"]==[20,18]
    assert client.get(attach).status_code==200
    candidate=f"/training/media/{identifier}/{edited['version']}"
    assert client.get(candidate).status_code==404
    transition(client,identifier,"publish",expected_version=edited["version"])
    assert client.get(attach).status_code==404 and client.get(candidate).status_code==200
    transition(client,identifier,"rollback",target_version=version)
    assert client.get(attach).status_code==200
    transition(client,identifier,"archive",confirm=1)
    assert client.get(attach).status_code==200
    upload(client,picture(),"replacement.png")
    replacement=last_asset(app)
    transition(client,replacement["id"],"publish")
    transition(client,identifier,"archive",confirm=1,replacement=replacement["id"])
    assert client.get(attach).status_code==404
    assert create_app(settings).test_client().get(f"/training/media/{replacement['id']}/{replacement['version']}").status_code==200
    transition(client,identifier,"restore")
    transition(client,identifier,"archive",confirm=1)
    transition(client,identifier,"purge",confirm=1)
    assert client.get(path).status_code==404
    logs=client.get("/admin/media/audit?format=csv")
    assert b"rollback" in logs.data and b"purge" in logs.data
    with app.app_context():
        assert not get_db().execute("PRAGMA foreign_key_check").fetchall()


def test_training_enquiries_and_confidential_applicant_records(portal):
    app,_,accounts=portal
    client=app.test_client()
    signin(client,accounts,"super_admin")
    fields={"name":"Training applicant","email":"applicant@example.org","phone":"+91 9876543210",
            "category":"professional","requirements":"I would like a training program for developers.","consent":"1"}
    assert post(client,"/training/enquire",**fields).status_code==303
    assert post(client,"/training/enquire",**fields).status_code==303
    assert post(client,"/training/enquire",**{**fields,"consent":"0"}).status_code==400
    assert post(client,"/training/enquire",**{**fields,"category":"internship"}).status_code==400
    with app.app_context():
        db=get_db()
        assert db.execute("SELECT count(*) FROM training_enquiries").fetchone()[0]==1
        reference=db.execute("SELECT id FROM training_enquiries").fetchone()[0]
    assert client.get(f"/admin/training/enquiries/{reference}").status_code==200
    assert post(client,f"/admin/training/enquiries/{reference}",status="Under Review").status_code==303
    assert b"Under Review" in client.get("/admin/training/enquiries?format=csv").data
    with app.app_context():
        internship = get_db().execute("SELECT * FROM training_records WHERE kind='internship' ORDER BY id LIMIT 1").fetchone()
    form = {"name":internship["name"],"slug":internship["slug"],"position":10,"status":"published",
            "revision":internship["revision"],"availability":"Applications Open","deadline":"2099-12-31",
            "positions":"2","mentorship":"Supervised by the training team"}
    assert post(client,f"/admin/training/edit/{internship['id']}",**form).status_code==303
    resume_pdf=BytesIO()
    Image.new("RGB",(32,24),"white").save(resume_pdf,"PDF")
    assert post(client,"/training/enquire",**{**fields,"category":"internship",
                "internship_3":internship["name"],"resume":(BytesIO(resume_pdf.getvalue()),"resume.pdf")}).status_code==303
    with app.app_context():
        reference=get_db().execute("SELECT id FROM training_enquiries WHERE category='internship'").fetchone()[0]
    download=client.get(f"/admin/training/enquiries/{reference}/resume")
    assert download.data==resume_pdf.getvalue() and "attachment" in download.headers["Content-Disposition"]
    signin(client,accounts,"admin")
    assert client.get(f"/admin/training/enquiries/{reference}/resume").status_code==403
    signin(client,accounts,"content_editor")
    assert client.get("/admin/training/enquiries?format=csv").status_code==403


def test_training_artwork_is_unique_and_served_from_the_media_library(portal):
    app, _, accounts = portal
    with app.app_context():
        rows = get_db().execute("""
            SELECT r.kind,r.slug,r.status,m.slot,m.asset_id,a.published_version,f.data
            FROM training_records r JOIN training_media m ON m.record_id=r.id AND m.slot IN ('visual','icon')
            JOIN media_assets a ON a.id=m.asset_id
            JOIN media_versions v ON v.id=a.published_version
            JOIN media_files f ON f.id=v.optimized_file
        """).fetchall()
        visuals = [row for row in rows if row["slot"] == "visual"]
        assert len(visuals) == get_db().execute("SELECT count(*) FROM training_records").fetchone()[0]
        assert len({sha256(row["data"]).digest() for row in visuals}) == len(visuals)
    visitor = app.test_client()
    public = visitor.get("/training").data
    assert b'id="faq"' not in public
    assert b"Frequently Asked Questions" not in public
    assert b"Who can participate in the training programs?" not in public
    icon_sections = {"hero","about","program","domain","corporate","internship","international","method","mode"}
    for row in rows:
        route = f"/training/media/{row['asset_id']}/{row['published_version']}"
        response = visitor.get(route)
        is_faq = row["kind"] == "faq" or (row["kind"], row["slug"]) == ("section", "faq")
        if row["status"] != "published" or is_faq:
            assert route.encode() not in public
            assert response.status_code == 404
            continue
        uses_icon = row["kind"] == "section" and row["slug"] in icon_sections
        if row["slot"] == ("icon" if uses_icon else "visual"):
            assert route.encode() in public
            assert response.mimetype == ("image/svg+xml" if uses_icon else "image/webp")
            if uses_icon:
                assert response.data == row["data"]
            else:
                with Image.open(BytesIO(response.data)) as image:
                    image.load()
                    assert image.width >= 320
        else:
            assert route.encode() not in public
    hero = next(row for row in visuals if row["slug"] == "hero")
    signin(visitor, accounts, "super_admin")
    original = visitor.get(f"/admin/media/{hero['asset_id']}/download/{hero['published_version']}/original")
    assert original.data == (training_artwork.ARTWORK / "section-hero.jpg").read_bytes()


def test_artwork_upgrade_preserves_admin_choices_and_is_repeatable(tmp_path, monkeypatch):
    settings = {"TESTING": True, "DATABASE": str(tmp_path / "legacy.db")}
    with monkeypatch.context() as old:
        old.setattr(training_artwork, "ARTWORK", tmp_path)
        old.setattr(training_portal, "ARTWORK", tmp_path)
        app = create_app(settings)

    def slot(slug):
        return get_db().execute("""
            SELECT a.* FROM training_media a JOIN training_records r ON r.id=a.record_id
            WHERE r.kind='section' AND r.slug=? AND a.slot='visual'
        """, (slug,)).fetchone()

    with app.app_context():
        db = get_db()
        untouched = slot("hero")
        removed = slot("corporate")
        customized = slot("enquiry")
        with db:
            db.execute("DELETE FROM training_records WHERE slug='cybersecurity-awareness-internship'")
            db.execute("UPDATE training_media SET asset_id=NULL WHERE record_id=? AND slot='visual'",
                       (removed["record_id"],))
            original = asset(customized["asset_id"])
            version = get_version(original["id"])
            editor = create_admin("artwork_admin", "TrainingExample#9", "admin")
            image = (picture(), "image/png", "custom-enquiry.png")
            _, edited_version = add_version(original["id"], editor, image, image, version["settings"])
            db.execute("UPDATE media_assets SET published_version=? WHERE id=?", (edited_version, original["id"]))

    app = create_app(settings)
    with app.app_context():
        first = slot("hero")
        assert first["asset_id"] == first["default_asset_id"] != untouched["asset_id"]
        assert slot("corporate")["asset_id"] is None
        assert slot("corporate")["default_asset_id"] != removed["default_asset_id"]
        assert slot("enquiry")["asset_id"] == customized["asset_id"]
        assert slot("enquiry")["default_asset_id"] != customized["default_asset_id"]
        assert asset(customized["asset_id"])["published_version"] == edited_version
        assert get_db().execute("SELECT 1 FROM training_records WHERE slug='cybersecurity-awareness-internship'").fetchone()
        count = get_db().execute("SELECT count(*) FROM media_assets").fetchone()[0]
    app = create_app(settings)
    with app.app_context():
        assert slot("hero")["asset_id"] == first["asset_id"]
        assert get_db().execute("SELECT count(*) FROM media_assets").fetchone()[0] == count


def test_awareness_internship_accepts_enquiries_without_a_resume(portal):
    app, _, accounts = portal
    client = app.test_client()
    signin(client, accounts, "viewer")
    program = "Cybersecurity Awareness Training Internship"
    page = client.get("/training", query_string={"category":"internship","program":program})
    assert b"Available by enquiry" in page.data and b"Request Internship Details" in page.data
    assert b'data-open="0" selected' in page.data
    assert b'type="file" name="resume"' not in page.data
    fields = {"name":"Training applicant", "email":"awareness@example.org", "phone":"+91 9876543210",
              "category":"internship", "requirements":"I want to learn everyday cybersecurity skills.",
              "consent":"1", "internship_3":program}
    assert post(client, "/training/enquire", **fields).status_code == 303
    pdf = BytesIO()
    Image.new("RGB", (32, 24), "white").save(pdf, "PDF")
    assert post(client, "/training/enquire", **fields,
                resume=(BytesIO(pdf.getvalue()), "resume.pdf")).status_code == 400
    with app.app_context():
        record = get_db().execute("SELECT fields,resume FROM training_enquiries").fetchone()
        assert program in record["fields"] and record["resume"] is None


@pytest.mark.parametrize(("suffix","codec","mime"), [
    (".mp4","libx264","video/mp4"),(".webm","libvpx-vp9","video/webm"),
])
def test_video_ingest_uses_a_real_decoder_and_retains_original(portal,tmp_path,suffix,codec,mime):
    app,_,accounts=portal
    client=app.test_client()
    signin(client,accounts,"super_admin")
    file=tmp_path/f"test{suffix}"
    subprocess.run([get_ffmpeg_exe(),"-loglevel","error","-f","lavfi","-i","color=black:size=64x48",
                    "-frames:v","2","-c:v",codec,str(file)],check=True,capture_output=True,timeout=15)
    original=file.read_bytes()
    previous=last_asset(app)["id"]
    upload(client,original,file.name)
    recorded=last_asset(app)
    assert recorded["id"]>previous and recorded["mime"]==mime
    path=f"/admin/media/{recorded['id']}/download/{recorded['version']}"
    assert client.get(f"{path}/original").data==original
    assert client.get(f"{path}/optimized").mimetype==mime
    assert recorded["settings"]["dimensions"]==[64,48]

