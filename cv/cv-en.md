<!--
  ATS-FRIENDLY CV (ENGLISH) - built from the LinkedIn profile export.
  Keep single-column, no tables/images. Rebuild: ./build.sh en  (output: cv-en.pdf)
  HTML comments like this one are NOT rendered in the PDF.
-->

# Enrique M. Talavera

<p class="contact">
Staff Software Engineer / System Architect •
Asunción, Paraguay •
hi@kiquetal.dev<br>
LinkedIn: https://www.linkedin.com/in/kiquetal •
GitHub: https://github.com/kiquetal •
Website: https://kiquetal.dev
</p>

## Summary

Staff Software Engineer and System Architect with over 15 years of experience, focused on
identity, authorization and API security: Keycloak, Istio service mesh and Apigee. Builds internal
platforms in Java 21 and on AWS serverless, with additional experience in Go and distributed systems. Holds four AWS certifications, Certified
Kubernetes Application Developer (CKAD) and Oracle Java SE 7 Programmer certifications
(OCAJP 7, OCPJP 7).

## Skills

- **Languages:** Java (Java 21), Go, PHP, PL/SQL, JavaScript
- **Cloud & Infrastructure:** Amazon Web Services (AWS), Kubernetes, Docker, cloud security
- **Backend & Integration:** Oracle ADF, SOA, BPEL, web services, Apigee (API management), Quarkus, NATS
- **Databases:** MySQL, PostgreSQL, SQL Server, Oracle, Neo4j
- **Security & Identity:** SPIFFE/SPIRE, mTLS, Envoy, Istio, Keycloak, Amazon Cognito, AWS KMS, authorization (authz)

## Experience

### Software Engineer / System Architect — Edge Mobile Ideas, Paraguay
06/2012 – Present

- Designed and built Nomos, an authorization (authz) layer deployed inside an Istio service mesh on Kubernetes, using Java and Neo4j. It defines which services each audience issued by an IdP can access, without modifying the backend services.
- Built Secrets Manager, an internal serverless application with single sign-on (SSO) and federated login that gives teams one place to obtain credentials for specific Apigee apps, and manages credentials for Amazon API Gateway, Amazon Cognito, AWS KMS and AWS Lambda.
- Created Caronte, an internal Java 21 wrapper that unified client credential creation in Keycloak and uses the audience to identify each application, which is the basis for later access restrictions.
- Earlier work: Android applications, an in-house PHP 5 framework, relational database optimization (MySQL, PostgreSQL, SQL Server) and geolocation features with the Google Maps API.

### Programmer — Konecta S.A., Paraguay
03/2011 – 03/2012

- Built systems on an SOA architecture using the Oracle ADF framework (JSF, Java, JavaScript, CSS).
- Translated PL/SQL to Java for use with code generators.
- Created and published web services and BPEL projects on Oracle Application Server (OAS).

## Education

### Computer Programming — Facultad Politécnica, Universidad Nacional de Asunción
Paraguay • 2008 – 2013

## Certifications

- AWS Certified Solutions Architect – Professional — Amazon Web Services
- AWS Certified Security – Specialty — Amazon Web Services
- AWS Certified Solutions Architect – Associate — Amazon Web Services
- AWS Certified Developer – Associate — Amazon Web Services
- Certified Kubernetes Application Developer (CKAD) — Cloud Native Computing Foundation
- Oracle Certified Professional, Java SE 7 Programmer (OCPJP 7) — Oracle
- Oracle Certified Associate, Java SE 7 Programmer (OCAJP 7) — Oracle

## Projects

### Proteus — https://github.com/kiquetal/proteus-oss
- Zero-trust service mesh on AWS ECS Fargate using SPIFFE/SPIRE and Envoy, with a custom ECS node attestor plugin that replaces join tokens with IAM-role-based attestation.

### Technical blog — https://kiquetal.dev
- Bilingual (English/Spanish) engineering blog on cloud security, AWS, service identity, Istio and Java.

## References

Available upon request.
