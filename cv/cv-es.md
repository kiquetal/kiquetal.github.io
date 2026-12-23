<!--
  CV AMIGABLE CON ATS (ESPAÑOL) - construido desde la exportación del perfil de LinkedIn.
  Mantener una sola columna, sin tablas ni imágenes. Reconstruir: ./build.sh es  (salida: cv-es.pdf)
  Los comentarios HTML como este NO se muestran en el PDF.
-->

# Enrique M. Talavera

<p class="contact">
Ingeniero de Software Staff / Arquitecto de Sistemas •
Asunción, Paraguay •
hi@kiquetal.dev<br>
LinkedIn: https://www.linkedin.com/in/kiquetal •
GitHub: https://github.com/kiquetal •
Sitio web: https://kiquetal.dev
</p>

## Resumen

Ingeniero de Software Staff y Arquitecto de Sistemas con más de 15 años de experiencia, enfocado en
identidad, autorización y seguridad de APIs: Keycloak, malla de servicios Istio y Apigee. Construye
plataformas internas en Java 21 y AWS serverless, con experiencia adicional en Go y sistemas distribuidos. Cuenta con cuatro
certificaciones de AWS, Certified Kubernetes Application Developer (CKAD) y certificaciones
Oracle Java SE 7 Programmer (OCAJP 7, OCPJP 7).

## Habilidades

- **Lenguajes:** Java (Java 21), Go, PHP, PL/SQL, JavaScript
- **Nube e infraestructura:** Amazon Web Services (AWS), Kubernetes, Docker, seguridad en la nube
- **Backend e integración:** Oracle ADF, SOA, BPEL, servicios web, Apigee (gestión de APIs), Quarkus, NATS
- **Bases de datos:** MySQL, PostgreSQL, SQL Server, Oracle, Neo4j
- **Seguridad e identidad:** SPIFFE/SPIRE, mTLS, Envoy, Istio, Keycloak, Amazon Cognito, AWS KMS, autorización (authz)

## Experiencia

### Ingeniero de Software / Arquitecto de Sistemas — Edge Mobile Ideas, Paraguay
06/2012 – Presente

- Diseño y desarrollo de Nomos, una capa de autorización (authz) desplegada dentro de una malla Istio sobre Kubernetes, con Java y Neo4j. Restringe el acceso a servicios específicos: define qué servicios puede consumir cada audiencia emitida por un IdP, sin modificar los servicios backend.
- Desarrollo de Secrets Manager, una aplicación serverless interna con inicio de sesión único (SSO) y login federado que ofrece a los equipos un lugar central para obtener credenciales de apps específicas en Apigee, y gestiona credenciales de Amazon API Gateway, Amazon Cognito, AWS KMS y AWS Lambda.
- Creación de Caronte, un wrapper interno en Java 21 que unificó la creación de credenciales de cliente en Keycloak y usa la audiencia para identificar a cada aplicación, base de las restricciones de acceso posteriores.
- Trabajo previo: aplicaciones Android, un framework propio en PHP 5, optimización de bases de datos relacionales (MySQL, PostgreSQL, SQL Server) y geolocalización con la API de Google Maps.

### Programador — Konecta S.A., Paraguay
03/2011 – 03/2012

- Desarrollo de sistemas con arquitectura SOA usando el framework Oracle ADF (JSF, Java, JavaScript, CSS).
- Traducción de PL/SQL a Java para su uso con generadores de código.
- Creación y publicación de servicios web y proyectos BPEL sobre Oracle Application Server (OAS).

## Educación

### Programación de Computadoras — Facultad Politécnica, Universidad Nacional de Asunción
Paraguay • 2008 – 2013

## Certificaciones

- AWS Certified Solutions Architect – Professional — Amazon Web Services
- AWS Certified Security – Specialty — Amazon Web Services
- AWS Certified Solutions Architect – Associate — Amazon Web Services
- AWS Certified Developer – Associate — Amazon Web Services
- Certified Kubernetes Application Developer (CKAD) — Cloud Native Computing Foundation
- Oracle Certified Professional, Java SE 7 Programmer (OCPJP 7) — Oracle
- Oracle Certified Associate, Java SE 7 Programmer (OCAJP 7) — Oracle

## Proyectos

### Proteus — https://github.com/kiquetal/proteus-oss
- Malla de servicios zero-trust sobre AWS ECS Fargate con SPIFFE/SPIRE y Envoy, con un plugin personalizado de atestación de nodos ECS que reemplaza los join tokens por atestación basada en roles IAM.

### Blog técnico — https://kiquetal.dev
- Blog de ingeniería bilingüe (inglés/español) sobre seguridad en la nube, AWS, identidad de servicios, Istio y Java.

## Referencias

Disponibles bajo solicitud.
