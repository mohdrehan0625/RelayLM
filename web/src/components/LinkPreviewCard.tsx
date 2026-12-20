type LinkPreviewCardProps = {
  title: string;
  detail: string;
  href: string;
};

export function LinkPreviewCard({ title, detail, href }: LinkPreviewCardProps) {
  return (
    <a className="link-preview" href={href} target="_blank" rel="noreferrer">
      <span className="link-preview-icon" aria-hidden="true">
        ↗
      </span>
      <span>
        <strong>{title}</strong>
        <span className="link-preview-detail">{detail}</span>
      </span>
    </a>
  );
}
