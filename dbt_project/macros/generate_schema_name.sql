{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set schema_map = {
        'analytics': 'ANALYTICS_SCHEMA',
        'staging': 'STAGING_SCHEMA'
    } -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif custom_schema_name in schema_map -%}
        {{ schema_map[custom_schema_name] }}
    {%- else -%}
        {{ custom_schema_name | trim | upper }}
    {%- endif -%}
{%- endmacro %}
