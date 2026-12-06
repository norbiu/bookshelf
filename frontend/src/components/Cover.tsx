import { useState } from "react";
import { ro } from "../i18n/ro";

/** A book cover from its external URL, with a warm placeholder when missing or broken. */
export function Cover({ url, title, size = "small" }: { url: string | null; title: string; size?: "small" | "large" }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const showImage = url !== null && failedUrl !== url;
  return (
    <div className={`cover cover--${size}`}>
      {showImage ? (
        <img
          src={url}
          alt={ro.book.coverAlt(title)}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailedUrl(url)}
        />
      ) : (
        <div className="cover__placeholder" role="img" aria-label={ro.book.noCover}>
          <span aria-hidden="true">{title.trim().charAt(0).toLocaleUpperCase("ro") || "?"}</span>
        </div>
      )}
    </div>
  );
}
