import type { ReactNode, ElementType } from "react";

interface ContainerProps {
  children: ReactNode;
  as?: ElementType;
  className?: string;
}

export function Container({ children, as: Tag = "div", className = "" }: ContainerProps) {
  const Component = Tag;
  return (
    <Component className={`mx-auto w-full max-w-[var(--container-content)] px-6 md:px-10 ${className}`}>
      {children}
    </Component>
  );
}
