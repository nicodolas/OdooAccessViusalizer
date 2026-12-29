FROM odoo:19.0

USER root
COPY . /mnt/extra-addons/odoo_access_visualizer
RUN chown -R odoo:odoo /mnt/extra-addons/odoo_access_visualizer
USER odoo

