"use client";

import { useState } from "react";

const steps = [
  { title: "Create", description: "Describe what you taught. Approve the objectives and share one classroom code.",
    label: "Teacher instruction", example: "Check slow start and congestion avoidance for two minutes.", result: "Review the objectives and confirm the lobby." },
  { title: "Speak", description: "Students explain how they think, one question at a time, by voice or text.",
    label: "Student explanation", example: "I think the window keeps doubling until a packet is lost.", result: "Review or edit the transcript before submitting." },
  { title: "Diagnose", description: "Follow-up questions probe possible misunderstandings. The class map shows aggregate evidence.",
    label: "Follow-up question", example: "Suppose the window reaches the threshold without a loss. What would happen next?", result: "The teacher sees concept-level findings." },
  { title: "Revisit", description: "Teach the concept again, then check whether understanding changed with a new question.",
    label: "Teacher instruction", example: "Show the threshold misconception. Then check slow start again.", result: "Compare the same concept for returning participants." },
];

export function ClassroomWalkthrough() {
  const [active, setActive] = useState(0);
  const step = steps[active];
  return <section id="how-it-works" className="landing-section" aria-labelledby="walkthrough-title">
    <h2 id="walkthrough-title" className="landing-heading">From a voice to a teaching decision.</h2>
    <div className="step-grid" aria-label="Explore the classroom workflow">
      {steps.map((item, index) => <button type="button" key={item.title} aria-pressed={index === active}
        className="step-card" onClick={() => setActive(index)}>
        <span className="step-number">0{index + 1}</span>
        <strong>{item.title}</strong>
        <span>{item.description}</span>
      </button>)}
    </div>
    <div className="step-example" aria-live="polite">
      <div><p className="caption">Illustrative example</p><h3>{step.label}</h3><p>{step.result}</p></div>
      <blockquote>“{step.example}”</blockquote>
    </div>
  </section>;
}
