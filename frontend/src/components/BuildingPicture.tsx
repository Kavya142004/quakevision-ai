import { placeInPicture, type Bounds } from "../lib/quake";

const METRES = 64; // the network sees a square of this size
const DEGREE = 111_320; // metres in one degree of latitude

type Props = {
  bounds: Bounds;
  longitude: number;
  latitude: number;
  picture: "before" | "after";
  label: string;
};

/** Shows the place of one building, cut out of the large picture with CSS. */
export function BuildingPicture({
  bounds,
  longitude,
  latitude,
  picture,
  label,
}: Props) {
  const [[south], [north]] = bounds;
  const { x, y } = placeInPicture(bounds, longitude, latitude);
  const height = ((north - south) * DEGREE) / METRES; // so many squares fit into the large picture
  const width = height * pictureRatio(bounds);
  const position = (part: number, squares: number) =>
    `${((part * squares - 0.5) / (squares - 1)) * 100}%`;
  return (
    <figure className="min-w-0">
      <div
        role="img"
        aria-label={`Satellite picture: ${label}`}
        className="aspect-square w-full rounded bg-hover"
        style={{
          backgroundImage: `url(/area-${picture}.jpg)`,
          backgroundSize: `${width * 100}% ${height * 100}%`,
          backgroundPosition: `${position(x, width)} ${position(y, height)}`,
        }}
      />
      <figcaption className="mt-1.5 text-sm text-muted">{label}</figcaption>
    </figure>
  );
}

function pictureRatio([[south, west], [north, east]]: Bounds) {
  const middle = ((south + north) / 2) * (Math.PI / 180);
  return ((east - west) * Math.cos(middle)) / (north - south);
}
