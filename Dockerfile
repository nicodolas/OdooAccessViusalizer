FROM odoo:19.0

USER root
COPY . /mnt/extra-addons/OdooAccessViusalizer
RUN chown -R odoo:odoo /mnt/extra-addons/OdooAccessViusalizer
USER odoo

