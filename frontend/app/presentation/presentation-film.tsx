import type { UiLocale } from "../../lib/locale-url";
import styles from "./presentation.module.css";

const filmAssets = {
  fr: { source: "/sysgec-60s.mp4", poster: "/sysgec-60s-affiche.webp" },
  ar: { source: "/sysgec-60s-ar.mp4", poster: "/sysgec-60s-ar-affiche.webp" },
};

export function PresentationFilm({ locale, title, download, assetPrefix }: {
  locale: UiLocale; title: string; download: string; assetPrefix: string;
}) {
  const { source, poster } = filmAssets[locale];
  const videoUrl = assetPrefix + source;

  return (
    <div className={styles.film} id="video">
      <h3 id="video-title">{title}</h3>
      <video
        key={locale}
        aria-labelledby="video-title"
        controls
        playsInline
        preload="none"
        poster={assetPrefix + poster}
        width={1920}
        height={1080}
      >
        <source src={videoUrl} type="video/mp4" />
        <a href={videoUrl}>{download}</a>
      </video>
    </div>
  );
}
