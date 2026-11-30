import Image from "next/image";
import Link from "next/link";
import { Brand } from "@/components/brand";
import { ClassroomWalkthrough } from "@/components/classroom-walkthrough";
import { SystemStatus } from "@/components/system-status";
import classroom from "./assets/classroom.webp";

function RoleLink({ href, children, featured = false }: { href: string; children: string; featured?: boolean }) {
  return <Link href={href} className={`role-link${featured ? " role-link-featured" : ""}`}>
    {children}<span aria-hidden="true">↗</span>
  </Link>;
}

export default function Home() {
  return (
    <div className="landing">
      <header className="app-nav">
        <Brand />
        <nav aria-label="Main navigation">
          <a href="#how-it-works">How it works</a>
          <Link href="/teacher/new" className="button-primary nav-teacher">Teacher access</Link>
        </nav>
      </header>
      <main id="main">
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="hero-copy">
            <p className="caption">Giving every classroom a collective voice</p>
            <h1 id="landing-title">Every classroom has <span>a voice.</span></h1>
            <p className="landing-lead">Find the gaps students never say out loud. Turn private, multilingual explanations into a clear next step for your class.</p>
            <div className="role-actions">
              <RoleLink href="/teacher/new" featured>Start a session</RoleLink>
              <RoleLink href="/join">Join a class</RoleLink>
            </div>
          </div>
          <figure className="hero-media">
            <Image src={classroom} alt="Illustration of an adult student explaining an answer into a phone"
              sizes="(max-width: 767px) 92vw, (max-width: 1100px) 46vw, 570px" preload />
            <figcaption className="hero-caption">
              <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
              <span><small>Illustrative student response</small><strong>“Here’s how I thought about it.”</strong></span>
            </figcaption>
          </figure>
        </section>
        <section className="landing-section landing-contrast">
          <h2 className="landing-heading">Silence isn’t understanding.</h2>
          <p>Give every student a way to explain their reasoning. See where ideas start to diverge, choose what to teach again, and check what changed.</p>
        </section>
        <ClassroomWalkthrough />
        <section className="landing-section language-band" aria-label="Supported input languages">
          <h2>In their own words.</h2>
          <ul><li>English</li><li lang="hi">हिन्दी</li><li lang="ta">தமிழ்</li><li>Hinglish</li><li>Tanglish</li></ul>
          <p>Students can review and correct their transcript before sharing it.</p>
        </section>
      </main>
      <footer className="landing-footer">
        <Brand />
        <SystemStatus />
      </footer>
    </div>
  );
}
