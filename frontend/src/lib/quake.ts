import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "./api";

export type Quake = {
  event: string;
  time: string;
  magnitude: number;
  latitude: number;
  longitude: number;
  depth: number;
};

export type Estimate = {
  id: string;
  name: string;
  event: string | null;
  quake_time: string | null;
  latitude: number | null;
  longitude: number | null;
  official: number | null;
  magnitude: number;
  created_at: string;
};

export type Station = {
  station: string;
  distance: number | null;
  magnitude: number;
  largest: number; // metres per second
  plot: [number, number][];
};

export type EstimateDetail = Estimate & { stations: Station[] };

export type Building = {
  id: number;
  longitude: number;
  latitude: number;
  probability: number;
  marked_destroyed: boolean;
  review: Review | null;
  reviewed_at: string | null;
  destroyed: boolean;
};
export type Review = "destroyed" | "damaged" | "standing";
export type Place = { longitude: number; latitude: number; destroyed: number };
export type Bounds = [[number, number], [number, number]]; // south-west, north-east

export type Area = {
  name: string;
  bounds: Bounds;
  before: string;
  after: string;
  limit: number;
  right_alarms: number;
  buildings: Building[];
  worst_places: Place[];
};

export const percent = (value: number, digits = 0) =>
  `${(value * 100).toFixed(digits)}%`;

/** 0.00012 m/s -> "0.12 mm/s" */
export function formatSpeed(metres: number) {
  const mm = metres * 1000;
  if (mm >= 1) return `${mm.toFixed(1)} mm/s`;
  if (mm >= 0.001) return `${(mm * 1000).toFixed(0)} µm/s`;
  return `${(mm * 1e6).toFixed(0)} nm/s`;
}

/** Height of a point on a web map (Mercator projection). */
const mercator = (latitude: number) =>
  Math.log(Math.tan(Math.PI / 4 + (latitude * Math.PI) / 360));

/** Where is this place in the picture of the area? From 0 to 1, from the top left corner. */
export function placeInPicture(
  bounds: Bounds,
  longitude: number,
  latitude: number,
) {
  const [[south, west], [north, east]] = bounds;
  return {
    x: (longitude - west) / (east - west),
    y:
      (mercator(north) - mercator(latitude)) /
      (mercator(north) - mercator(south)),
  };
}

export const useArea = () =>
  useQuery({ queryKey: ["area"], queryFn: () => api.get<Area>("/area") });

/** Starts an estimate for an earthquake of the catalog and opens the result. */
export function useEstimateQuake() {
  const navigate = useNavigate();
  const queries = useQueryClient();
  return useMutation({
    mutationFn: (event: string) =>
      api.post<EstimateDetail>("/magnitudes", { event }),
    onSuccess: (estimate) => {
      queries.setQueryData(["estimate", estimate.id], estimate);
      void queries.invalidateQueries({ queryKey: ["estimates"] });
      void queries.invalidateQueries({ queryKey: ["dashboard"] });
      navigate(`/app/estimates/${estimate.id}`);
    },
  });
}
