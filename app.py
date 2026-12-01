from datetime import datetime

from flask import Flask, render_template

from config import Config
from database.database import init_app as init_database
from database.website_content import seed_content
from database.catalog_seed import seed_starter_catalog
from database.security_tools_content import seed_security_tools_content
from database.service_catalog import seed_services
from database.training_portal import seed_training
from database.intelligence import seed_intelligence
from database.editorial_seed import seed_editorial
from database.editorial_public_seed import seed_public
from routes.about import about_blueprint, admin_about
from routes.admin import admin_blueprint
from routes.admin_tools import admin_tools_blueprint
from routes.admin_services import admin_services_blueprint
from routes.admin_content import admin_content_blueprint
from routes.content_hub import content_hub_blueprint
from routes.contact import contact_blueprint
from routes.home import home_blueprint
from routes.home_footer import admin_home_footer, footer_media
from routes.security_tools import security_tools_blueprint
from routes.services import services_blueprint
from routes.admin_media import admin_media, public_media
from routes.training_portal import admin_training, training_portal
from routes.intelligence_center import admin_intelligence, intelligence, register_intelligence_cli
from routes.live_updates import admin_live, live, register_live_forms
from routes.admin_research import admin_research
from routes.admin_blog import admin_blog
from routes.admin_case_studies import admin_projects
from routes.editorial_public import editorial_media, sitemap
from security.auth import init_app as init_auth
from security.csrf import init_app as init_csrf
from security.firewall import init_app as init_firewall
from security.media_access import can_media


def create_app(test_config=None) -> Flask:
    """Create and configure the AlphaX ZeroTech application."""
    application = Flask(__name__)
    application.config.from_object(Config)
    if test_config:
        application.config.update(test_config)
    application.register_blueprint(home_blueprint)
    application.register_blueprint(admin_home_footer)
    application.register_blueprint(footer_media)
    application.register_blueprint(about_blueprint)
    application.register_blueprint(admin_about)
    application.register_blueprint(services_blueprint)
    application.register_blueprint(contact_blueprint)
    application.register_blueprint(admin_blueprint)
    application.register_blueprint(admin_tools_blueprint)
    application.register_blueprint(admin_services_blueprint)
    application.register_blueprint(admin_content_blueprint)
    application.register_blueprint(security_tools_blueprint)
    application.register_blueprint(content_hub_blueprint)
    application.register_blueprint(admin_media)
    application.register_blueprint(public_media)
    application.register_blueprint(admin_training)
    application.register_blueprint(training_portal)
    application.register_blueprint(intelligence)
    application.register_blueprint(admin_intelligence)
    application.register_blueprint(admin_live)
    application.register_blueprint(live)
    application.register_blueprint(admin_research)
    application.register_blueprint(admin_blog)
    application.register_blueprint(admin_projects)
    application.register_blueprint(editorial_media)
    application.add_url_rule("/sitemap.xml", view_func=sitemap)
    register_live_forms(application)
    register_intelligence_cli(application)
    init_database(application)
    init_auth(application)
    init_csrf(application)
    init_firewall(application)
    with application.app_context():
        seed_content()
        seed_services()
        seed_security_tools_content()
        seed_starter_catalog()
        seed_training()
        seed_intelligence()
        seed_editorial()
        seed_public()
    application.jinja_env.globals["now_year"] = datetime.now().year
    application.jinja_env.globals["can_media"] = can_media

    @application.errorhandler(400)
    def bad_request(error):
        return render_template("500.html", error=error), 400

    @application.errorhandler(404)
    def not_found(error):
        return render_template("404.html", error=error), 404

    @application.errorhandler(429)
    def too_many_requests(error):
        return render_template("500.html", error=error), 429
    return application


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
