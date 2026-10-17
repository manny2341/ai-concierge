import Link from "next/link";
import { Check, CircleAlert, Images, ScanLine, Smartphone } from "lucide-react";
import { PropertyTabs } from "@/components/dashboard/PropertyTabs";
import {
  apiFetch,
  type DocumentJson,
  type PropertyJson,
  type ReconstructionJobJson,
  type RoomJson,
} from "@/lib/api";
import { requireSession } from "@/lib/session";
import { ImageUpload } from "../rooms/[roomId]/image-upload";
import { ReconstructionPanel } from "./reconstruction-panel";

export const dynamic = "force-dynamic";

const MINIMUM_TOTAL_PHOTOS = 20;
const RECOMMENDED_PHOTOS_PER_ROOM = 8;

function ProgressBar({ value }: { value: number }) {
  const safeValue = Math.max(0, Math.min(100, value));
  return (
    <div
      className="h-1.5 overflow-hidden rounded-full bg-secondary"
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(safeValue)}
    >
      <div className="h-full rounded-full bg-foreground" style={{ width: `${safeValue}%` }} />
    </div>
  );
}

export default async function PropertyCapturePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const session = await requireSession();
  const [property, rooms, documents, reconstructionJobs] = await Promise.all([
    apiFetch<PropertyJson>(`/properties/${id}`, { token: session.token }),
    apiFetch<RoomJson[]>(`/properties/${id}/rooms`, { token: session.token }),
    apiFetch<DocumentJson[]>(`/properties/${id}/documents`, { token: session.token }),
    apiFetch<ReconstructionJobJson[]>(`/properties/${id}/reconstructions`, {
      token: session.token,
    }),
  ]);

  const totalPhotos = rooms.reduce((sum, room) => sum + room.images.length, 0);
  const readyRooms = rooms.filter(
    (room) => room.images.length >= RECOMMENDED_PHOTOS_PER_ROOM,
  ).length;
  const hasMinimumPhotos = totalPhotos >= MINIMUM_TOTAL_PHOTOS;
  const everyRoomCovered = rooms.length > 0 && readyRooms === rooms.length;
  const readyForReview = hasMinimumPhotos && everyRoomCovered;
  const overallProgress = Math.min(
    100,
    Math.round(
      ((Math.min(totalPhotos / MINIMUM_TOTAL_PHOTOS, 1) +
        (rooms.length > 0 ? readyRooms / rooms.length : 0)) /
        2) *
        100,
    ),
  );

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div>
        <Link
          href="/dashboard/properties"
          className="text-sm text-muted-foreground hover:underline"
        >
          ← All properties
        </Link>
      </div>

      <header className="grid gap-5 rounded-xl border border-border bg-background p-6 md:grid-cols-[1fr_auto] md:items-end">
        <div>
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-muted-foreground">
            <ScanLine className="h-4 w-4" aria-hidden="true" />
            3D property twin · step 1 of 3
          </div>
          <h1 className="text-3xl font-semibold tracking-tight">Capture {property.name}</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">
            Build an overlapping photo set for every room. These are the verified source images
            the reconstruction pipeline will use to create the explorable tour.
          </p>
        </div>
        <span
          className={
            readyForReview
              ? "inline-flex w-fit items-center gap-2 rounded-full bg-emerald-100 px-3 py-1.5 text-sm font-medium text-emerald-900"
              : "inline-flex w-fit items-center gap-2 rounded-full bg-amber-100 px-3 py-1.5 text-sm font-medium text-amber-950"
          }
        >
          {readyForReview ? (
            <Check className="h-4 w-4" aria-hidden="true" />
          ) : (
            <CircleAlert className="h-4 w-4" aria-hidden="true" />
          )}
          {readyForReview ? "Ready for reconstruction review" : "Capture in progress"}
        </span>
      </header>

      <PropertyTabs
        propertyId={property.id}
        active="capture"
        counts={{ rooms: rooms.length, documents: documents.length }}
      />

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-lg border border-border bg-background p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Verified photos
          </p>
          <p className="mt-2 text-3xl font-semibold">{totalPhotos}</p>
          <p className="mt-1 text-sm text-muted-foreground">Minimum {MINIMUM_TOTAL_PHOTOS}</p>
        </div>
        <div className="rounded-lg border border-border bg-background p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Rooms covered
          </p>
          <p className="mt-2 text-3xl font-semibold">
            {readyRooms}/{rooms.length}
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            {RECOMMENDED_PHOTOS_PER_ROOM}+ photos per room
          </p>
        </div>
        <div className="rounded-lg border border-border bg-background p-5">
          <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Supporting files
          </p>
          <p className="mt-2 text-3xl font-semibold">{documents.length}</p>
          <Link
            href={`/dashboard/properties/${property.id}/documents`}
            className="mt-1 inline-block text-sm text-muted-foreground underline underline-offset-4 hover:text-foreground"
          >
            Add a floor plan
          </Link>
        </div>
      </section>

      <section className="rounded-lg border border-border bg-background p-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="font-semibold">Capture readiness</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Both overall coverage and room-by-room overlap are checked.
            </p>
          </div>
          <span className="text-sm font-semibold">{overallProgress}%</span>
        </div>
        <div className="mt-4">
          <ProgressBar value={overallProgress} />
        </div>
      </section>

      <section className="stone-surface rounded-xl border border-border p-6">
        <div className="flex items-start gap-4">
          <div className="rounded-full bg-background p-2.5">
            <Smartphone className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-semibold">How to capture each room</h2>
            <ol className="mt-4 grid gap-4 text-sm md:grid-cols-3">
              <li>
                <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  01 · Start wide
                </span>
                Stand at the doorway and capture the whole room before moving inside.
              </li>
              <li>
                <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  02 · Keep overlap
                </span>
                Move slowly around the walls. Keep roughly two-thirds of the previous view in the
                next photo.
              </li>
              <li>
                <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  03 · Connect spaces
                </span>
                Photograph doors, corridors and transitions so the reconstruction can join rooms.
              </li>
            </ol>
            <p className="mt-5 border-t border-border/70 pt-4 text-xs leading-5 text-muted-foreground">
              Use natural light, avoid people and mirrors where possible, and do not zoom. The tour
              will be labelled as capture-backed, but it is not a certified measurement or survey.
            </p>
          </div>
        </div>
      </section>

      <section>
        <div className="mb-4 flex items-end justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold">Room capture sets</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Take or upload one clear, overlapping photo at a time.
            </p>
          </div>
          <Link
            href={`/dashboard/properties/${property.id}/rooms/new`}
            className="text-sm font-medium underline underline-offset-4"
          >
            + Add missing room
          </Link>
        </div>

        {rooms.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border bg-background p-8 text-center">
            <Images className="mx-auto h-7 w-7 text-muted-foreground" aria-hidden="true" />
            <h3 className="mt-3 font-semibold">Add the rooms before capturing</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Room names keep every source image attached to the correct space.
            </p>
            <Link
              href={`/dashboard/properties/${property.id}/rooms/new`}
              className="mt-4 inline-flex h-9 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground"
            >
              Add first room
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {rooms.map((room) => {
              const roomProgress = Math.min(
                100,
                Math.round((room.images.length / RECOMMENDED_PHOTOS_PER_ROOM) * 100),
              );
              const roomReady = room.images.length >= RECOMMENDED_PHOTOS_PER_ROOM;
              return (
                <article
                  key={room.id}
                  className="grid gap-6 rounded-lg border border-border bg-background p-5 lg:grid-cols-[1fr_19rem]"
                >
                  <div>
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <h3 className="font-semibold">{room.name}</h3>
                        <p className="text-sm capitalize text-muted-foreground">
                          {room.room_type.replaceAll("_", " ")}
                        </p>
                      </div>
                      <span
                        className={
                          roomReady
                            ? "text-xs font-semibold text-emerald-700"
                            : "text-xs font-semibold text-amber-800"
                        }
                      >
                        {room.images.length}/{RECOMMENDED_PHOTOS_PER_ROOM} photos
                      </span>
                    </div>
                    <div className="mt-4">
                      <ProgressBar value={roomProgress} />
                    </div>
                    {room.images.length > 0 ? (
                      <div className="mt-4 flex gap-2 overflow-hidden">
                        {room.images.slice(0, 5).map((url, index) => (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            key={url}
                            src={url}
                            alt={`${room.name} capture ${index + 1}`}
                            className="h-20 w-20 shrink-0 rounded-md border border-border object-cover"
                          />
                        ))}
                        {room.images.length > 5 ? (
                          <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-md bg-secondary text-xs font-semibold">
                            +{room.images.length - 5}
                          </div>
                        ) : null}
                      </div>
                    ) : (
                      <p className="mt-4 rounded-md border border-dashed border-border p-4 text-sm text-muted-foreground">
                        No capture photos yet. Begin at the doorway.
                      </p>
                    )}
                  </div>
                  <div className="border-t border-border pt-5 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
                    <ImageUpload
                      propertyId={property.id}
                      roomId={room.id}
                      label="Take the next photo"
                      help="Use the rear camera and overlap the previous view · max 8 MB"
                      submitLabel="Add to capture set"
                      cameraCapture
                    />
                    <Link
                      href={`/dashboard/properties/${property.id}/rooms/${room.id}`}
                      className="mt-3 inline-block text-xs text-muted-foreground underline underline-offset-4 hover:text-foreground"
                    >
                      Review all room photos
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      <ReconstructionPanel
        propertyId={property.id}
        readyForReview={readyForReview}
        latestJob={reconstructionJobs[0] ?? null}
      />

      <section className="rounded-lg border border-border bg-secondary/35 p-6">
        <h2 className="font-semibold">What happens next?</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
          Once every room has sufficient overlap, AI Concierge will create a reconstruction job,
          estimate camera positions, and produce the first private 3D preview for operator review.
          Nothing will be published to guests automatically.
        </p>
      </section>
    </div>
  );
}
