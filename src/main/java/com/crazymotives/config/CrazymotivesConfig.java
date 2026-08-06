package com.crazymotives.config;

import com.crazymotives.CrazymotivesMod;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.fabricmc.loader.api.FabricLoader;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * The mod's configuration, read once from {@code config/crazymotives.json}.
 *
 * <p>Every field has a sane default and every field is read defensively: a
 * missing file, a missing key, a wrong type or a completely corrupt file all
 * fall back to the defaults instead of crashing the game. The file is written
 * back out (pretty printed, with every known key) after loading, so users get
 * a complete, self-documenting file the first time they run the mod.
 */
public final class CrazymotivesConfig {

	/** Speed multiplier of the golden minecart (cart tier). */
	public double goldenMinecartMultiplier = 5.0;

	/** Speed multiplier granted by a high-speed rail (track bonus). */
	public double highSpeedRailMultiplier = 20.0;

	/** Speed multiplier for a single layer of ballast under the rail. */
	public double ballastOneLayerMultiplier = 2.0;

	/** Speed multiplier for two layers of ballast under the rail. */
	public double ballastTwoLayersMultiplier = 5.0;

	/** Hard clamp on the final speed, in blocks per tick. */
	/** Fraction of a cart's ceiling reachable on ballast; high-speed rail always allows 100%. */
	public double ballastOneLayerCeilingFraction = 0.65;
	public double ballastTwoLayersCeilingFraction = 0.80;
	public double maxBlocksPerTick = 8.0;
	/**
	 * Bumped whenever a default changes in a way that must be pushed to configs
	 * that already exist on disk. v2: the global ceiling went 8 -> 16 so the
	 * per-tier caps (golden 8, diamond 11, netherite 14) are not all flattened
	 * to the same number on a high-speed rail.
	 */
	public int configVersion = CURRENT_VERSION;

	public static final int CURRENT_VERSION = 3;

	/** Force modded carts onto {@code NewMinecartBehavior} in every world. */
	public boolean forceNewMovement = true;

	private static volatile CrazymotivesConfig instance;

	private CrazymotivesConfig() {
	}

	/**
	 * @return the active config. Never {@code null}; if {@link #load()} was
	 *         never called (unit tests, early access from a mixin) a default
	 *         instance is created on the fly.
	 */
	public static CrazymotivesConfig get() {
		CrazymotivesConfig local = instance;
		if (local == null) {
			synchronized (CrazymotivesConfig.class) {
				local = instance;
				if (local == null) {
					local = new CrazymotivesConfig();
					instance = local;
				}
			}
		}
		return local;
	}

	/** Reads {@code config/crazymotives.json} and installs it as the active config. */
	public static CrazymotivesConfig load() {
		CrazymotivesConfig config = new CrazymotivesConfig();
		Path path = configPath();

		if (path != null && Files.isRegularFile(path)) {
			try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
				JsonElement parsed = JsonParser.parseReader(reader);
				if (parsed != null && parsed.isJsonObject()) {
					config.readFrom(parsed.getAsJsonObject());
				} else {
					CrazymotivesMod.LOGGER.warn("{} is not a JSON object - using defaults", path);
				}
			} catch (Exception broken) {
				CrazymotivesMod.LOGGER.warn("Could not read {} ({}) - using defaults",
						path, broken.toString());
			}
		}

		config.clampToSanity();
		instance = config;
		config.save();
		CrazymotivesMod.LOGGER.info(
				"Crazymotives config: golden={}x, highSpeedRail={}x, ballast={}x/{}x, clamp={} b/t, forceNewMovement={}",
				config.goldenMinecartMultiplier, config.highSpeedRailMultiplier,
				config.ballastOneLayerMultiplier, config.ballastTwoLayersMultiplier,
				config.maxBlocksPerTick, config.forceNewMovement);
		return config;
	}

	private void readFrom(JsonObject json) {
		goldenMinecartMultiplier = readDouble(json, "goldenMinecartMultiplier", goldenMinecartMultiplier);
		highSpeedRailMultiplier = readDouble(json, "highSpeedRailMultiplier", highSpeedRailMultiplier);
		ballastOneLayerMultiplier = readDouble(json, "ballastOneLayerMultiplier", ballastOneLayerMultiplier);
		ballastTwoLayersMultiplier = readDouble(json, "ballastTwoLayersMultiplier", ballastTwoLayersMultiplier);
		ballastOneLayerCeilingFraction = readDouble(json, "ballastOneLayerCeilingFraction", ballastOneLayerCeilingFraction);
		ballastTwoLayersCeilingFraction = readDouble(json, "ballastTwoLayersCeilingFraction", ballastTwoLayersCeilingFraction);
		maxBlocksPerTick = readDouble(json, "maxBlocksPerTick", maxBlocksPerTick);
		forceNewMovement = readBoolean(json, "forceNewMovement", forceNewMovement);
		configVersion = (int) readDouble(json, "configVersion", 1);

		// migration: a v1 file pins the old 8.0 ceiling, which would clamp every
		// tier to the same top speed on a high-speed rail.
		if (configVersion < 2 && maxBlocksPerTick <= 8.0) {
			maxBlocksPerTick = 16.0;
		}
		// v3: 16 was above what chunk loading can feed a rider; the tier ceilings
		// (wooden 1, golden 4, diamond 6, netherite 8) are the real limits now.
		if (configVersion < 3 && maxBlocksPerTick >= 16.0) {
			maxBlocksPerTick = 8.0;
		}
		configVersion = CURRENT_VERSION;
	}

	private JsonObject writeTo() {
		JsonObject json = new JsonObject();
		json.addProperty("goldenMinecartMultiplier", goldenMinecartMultiplier);
		json.addProperty("highSpeedRailMultiplier", highSpeedRailMultiplier);
		json.addProperty("ballastOneLayerMultiplier", ballastOneLayerMultiplier);
		json.addProperty("ballastTwoLayersMultiplier", ballastTwoLayersMultiplier);
		json.addProperty("ballastOneLayerCeilingFraction", ballastOneLayerCeilingFraction);
		json.addProperty("ballastTwoLayersCeilingFraction", ballastTwoLayersCeilingFraction);
		json.addProperty("maxBlocksPerTick", maxBlocksPerTick);
		json.addProperty("configVersion", configVersion);
		json.addProperty("forceNewMovement", forceNewMovement);
		return json;
	}

	private void save() {
		Path path = configPath();
		if (path == null) {
			return;
		}
		try {
			Files.createDirectories(path.getParent());
			Files.writeString(path,
					new GsonBuilder().setPrettyPrinting().create().toJson(writeTo()) + System.lineSeparator(),
					StandardCharsets.UTF_8);
		} catch (IOException | RuntimeException notWritable) {
			CrazymotivesMod.LOGGER.warn("Could not write {} ({})", path, notWritable.toString());
		}
	}

	/** Keeps a hand-edited file from producing NaN, negative or absurd speeds. */
	private void clampToSanity() {
		goldenMinecartMultiplier = sane(goldenMinecartMultiplier, 5.0);
		highSpeedRailMultiplier = sane(highSpeedRailMultiplier, 20.0);
		ballastOneLayerMultiplier = sane(ballastOneLayerMultiplier, 2.0);
		ballastTwoLayersMultiplier = sane(ballastTwoLayersMultiplier, 5.0);
		// 50 blocks/tick is the ceiling of the vanilla max_minecart_speed game rule.
		maxBlocksPerTick = Math.min(50.0, sane(maxBlocksPerTick, 8.0));
	}

	private static double sane(double value, double fallback) {
		if (!Double.isFinite(value) || value < 1.0) {
			return fallback;
		}
		return value;
	}

	private static double readDouble(JsonObject json, String key, double fallback) {
		try {
			JsonElement element = json.get(key);
			if (element != null && element.isJsonPrimitive() && element.getAsJsonPrimitive().isNumber()) {
				return element.getAsDouble();
			}
		} catch (RuntimeException ignored) {
			// fall through to the default
		}
		return fallback;
	}

	private static boolean readBoolean(JsonObject json, String key, boolean fallback) {
		try {
			JsonElement element = json.get(key);
			if (element != null && element.isJsonPrimitive() && element.getAsJsonPrimitive().isBoolean()) {
				return element.getAsBoolean();
			}
		} catch (RuntimeException ignored) {
			// fall through to the default
		}
		return fallback;
	}

	private static Path configPath() {
		try {
			return FabricLoader.getInstance().getConfigDir().resolve(CrazymotivesMod.MOD_ID + ".json");
		} catch (RuntimeException noLoader) {
			return null;
		}
	}
}
